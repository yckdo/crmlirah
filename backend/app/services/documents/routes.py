"""
Documents Service - CRM LIRAH
Gestion des documents
"""
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime, timezone, timedelta
import os
import aiofiles
from slugify import slugify
import secrets
import mimetypes
from uuid import UUID

from ...core.database import get_db
from ...core.config import settings
from ...models.document import Document
from ...models.folder import Folder
from ...models.access_token import AccessToken
from ...models.user import User, UserRole
from ..auth.routes import get_current_user, require_roles

router = APIRouter(prefix="/documents", tags=["Documents"])


# ============================================================
# Schemas
# ============================================================
class DocumentResponse(BaseModel):
    id: str
    slug: str
    original_filename: str
    mime_type: str
    size: int
    uploaded_at: str
    uploaded_by: Optional[str] = None
    is_active: bool
    folder_id: Optional[str] = None


class DocumentListResponse(BaseModel):
    documents: List[DocumentResponse]
    total: int


class FolderResponse(BaseModel):
    id: str
    name: str
    slug: str
    parent_id: Optional[str] = None
    created_at: str


class FolderListResponse(BaseModel):
    folders: List[FolderResponse]
    total: int


class FolderCreateRequest(BaseModel):
    name: str
    parent_id: Optional[str] = None


# ============================================================
# Helpers
# ============================================================
def generate_slug(filename: str) -> str:
    """Génère un slug unique"""
    name = os.path.splitext(filename)[0]
    base_slug = slugify(name) if name else "document"
    date_part = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    random_part = secrets.token_hex(4)
    return f"{base_slug}-{date_part}-{random_part}"


def _get_extension(filename: Optional[str]) -> str:
    if not filename:
        return ""
    return os.path.splitext(filename)[1].lower().strip()


def _guess_mime_from_extension(ext: str) -> Optional[str]:
    mapping = {
        ".pdf": "application/pdf",
        ".txt": "text/plain",
        ".html": "text/html",
        ".htm": "text/html",
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".gif": "image/gif",
    }
    return mapping.get(ext)


def _abs_private_root() -> str:
    return os.path.abspath(settings.PRIVATE_DOCS_PATH)


def _safe_join_private(*parts: str) -> str:
    base = _abs_private_root()
    candidate = os.path.abspath(os.path.join(base, *parts))
    if not (candidate == base or candidate.startswith(base + os.sep)):
        raise HTTPException(status_code=400, detail="Chemin invalide")
    return candidate


def _serialize_document(doc: Document) -> DocumentResponse:
    return DocumentResponse(
        id=str(doc.id),
        slug=doc.slug,
        original_filename=doc.original_filename,
        mime_type=doc.mime_type,
        size=doc.size,
        uploaded_at=doc.uploaded_at.isoformat(),
        uploaded_by=str(doc.uploaded_by) if doc.uploaded_by else None,
        is_active=doc.is_active,
        folder_id=str(doc.folder_id) if doc.folder_id else None,
    )


# ============================================================
# Routes Documents
# ============================================================
@router.post("", response_model=DocumentResponse)
async def upload_document(
    file: UploadFile = File(...),
    folder_id: Optional[str] = Form(default=None),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Upload un document"""
    # Vérifier le dossier si fourni
    folder = None
    if folder_id:
        try:
            folder_uuid = UUID(folder_id)
            result = await db.execute(select(Folder).where(Folder.id == folder_uuid))
            folder = result.scalar_one_or_none()
            if not folder:
                raise HTTPException(status_code=404, detail="Dossier introuvable")
        except ValueError:
            raise HTTPException(status_code=400, detail="folder_id invalide")

    # Valider extension
    ext = _get_extension(file.filename)
    allowed_ext = {".pdf", ".txt", ".html", ".htm", ".png", ".jpg", ".jpeg", ".gif"}
    if ext not in allowed_ext:
        raise HTTPException(status_code=400, detail=f"Extension non autorisée: {ext or '(vide)'}")

    guessed_mime = _guess_mime_from_extension(ext)
    if not guessed_mime:
        raise HTTPException(status_code=400, detail=f"Type MIME inconnu pour {ext}")

    # Lire contenu
    content = await file.read()
    if len(content) > settings.MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="Fichier trop volumineux")

    # Slug et sauvegarde
    slug = generate_slug(file.filename or "document")
    os.makedirs(settings.PRIVATE_DOCS_PATH, exist_ok=True)

    stored_rel_path = f"{slug}{ext}"
    abs_path = _safe_join_private(stored_rel_path)
    async with aiofiles.open(abs_path, "wb") as f:
        await f.write(content)

    # Insert DB
    doc = Document(
        slug=slug,
        filename=stored_rel_path,
        original_filename=file.filename or stored_rel_path,
        mime_type=guessed_mime,
        size=len(content),
        uploaded_by=user.id,
        folder_id=folder.id if folder else None,
    )

    db.add(doc)
    await db.commit()
    await db.refresh(doc)

    return _serialize_document(doc)


@router.get("", response_model=DocumentListResponse)
async def list_documents(
    include_inactive: bool = False,
    folder_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Liste des documents"""
    query = select(Document)

    if not include_inactive:
        query = query.where(Document.is_active == True)
    
    if folder_id:
        try:
            folder_uuid = UUID(folder_id)
            query = query.where(Document.folder_id == folder_uuid)
        except ValueError:
            pass

    query = query.order_by(Document.uploaded_at.desc())
    result = await db.execute(query)
    documents = result.scalars().all()

    return DocumentListResponse(
        documents=[_serialize_document(doc) for doc in documents],
        total=len(documents),
    )


# ============================================================
# Routes Dossiers (must come before parameterized routes)
# ============================================================
@router.post("/folders", response_model=FolderResponse)
async def create_folder(
    request: FolderCreateRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Créer un dossier"""
    slug = slugify(request.name) + "-" + secrets.token_hex(4)
    
    folder = Folder(
        name=request.name,
        slug=slug,
        parent_id=UUID(request.parent_id) if request.parent_id else None,
        created_by=user.id,
    )
    
    db.add(folder)
    await db.commit()
    await db.refresh(folder)
    
    return FolderResponse(
        id=str(folder.id),
        name=folder.name,
        slug=folder.slug,
        parent_id=str(folder.parent_id) if folder.parent_id else None,
        created_at=folder.created_at.isoformat(),
    )


@router.get("/folders", response_model=FolderListResponse)
async def list_folders(
    parent_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Liste des dossiers"""
    query = select(Folder)
    
    if parent_id:
        query = query.where(Folder.parent_id == UUID(parent_id))
    else:
        query = query.where(Folder.parent_id == None)
    
    query = query.order_by(Folder.name)
    result = await db.execute(query)
    folders = result.scalars().all()
    
    return FolderListResponse(
        folders=[
            FolderResponse(
                id=str(f.id),
                name=f.name,
                slug=f.slug,
                parent_id=str(f.parent_id) if f.parent_id else None,
                created_at=f.created_at.isoformat(),
            )
            for f in folders
        ],
        total=len(folders),
    )


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Détail d'un document"""
    try:
        doc_uuid = UUID(document_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="ID document invalide")
        
    result = await db.execute(select(Document).where(Document.id == doc_uuid))
    doc = result.scalar_one_or_none()

    if not doc:
        raise HTTPException(status_code=404, detail="Document non trouvé")

    return _serialize_document(doc)


@router.get("/{document_id}/download")
async def download_document(
    document_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Télécharger un document"""
    try:
        doc_uuid = UUID(document_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="ID document invalide")
        
    result = await db.execute(select(Document).where(Document.id == doc_uuid))
    doc = result.scalar_one_or_none()

    if not doc:
        raise HTTPException(status_code=404, detail="Document non trouvé")
    if not doc.is_active:
        raise HTTPException(status_code=410, detail="Document désactivé")

    abs_path = _safe_join_private(doc.filename)
    if not os.path.exists(abs_path):
        raise HTTPException(status_code=404, detail="Fichier introuvable")

    return FileResponse(
        path=abs_path,
        media_type=doc.mime_type,
        filename=doc.original_filename,
        headers={"Cache-Control": "no-store"},
    )


@router.delete("/{document_id}")
async def delete_document(
    document_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(UserRole.ADMIN, UserRole.DIRECTEUR)),
):
    """Soft delete document"""
    try:
        doc_uuid = UUID(document_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="ID document invalide")
        
    result = await db.execute(select(Document).where(Document.id == doc_uuid))
    doc = result.scalar_one_or_none()

    if not doc:
        raise HTTPException(status_code=404, detail="Document non trouvé")

    doc.is_active = False
    await db.commit()

    return {"message": "Document désactivé avec succès"}


# ============================================================
# Routes Tokens d'accès
# ============================================================
@router.post("/{document_id}/share")
async def create_share_link(
    document_id: str,
    expires_hours: int = 48,
    max_usage: int = 3,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Créer un lien de partage temporaire"""
    try:
        doc_uuid = UUID(document_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="ID document invalide")
        
    result = await db.execute(select(Document).where(Document.id == doc_uuid))
    doc = result.scalar_one_or_none()

    if not doc:
        raise HTTPException(status_code=404, detail="Document non trouvé")
    if not doc.is_active:
        raise HTTPException(status_code=410, detail="Document désactivé")

    token_value = secrets.token_urlsafe(32)
    expires_at = datetime.now(timezone.utc) + timedelta(hours=expires_hours)

    access_token = AccessToken(
        token=token_value,
        document_id=doc.id,
        expires_at=expires_at,
        max_usage=max_usage,
        created_by=user.id,
    )

    db.add(access_token)
    await db.commit()

    return {
        "token": token_value,
        "share_url": f"/d/{token_value}",
        "expires_at": expires_at.isoformat(),
        "max_usage": max_usage,
    }
