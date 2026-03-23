# ============================================================
# GED LIRAH — Admin Documents Router
# ============================================================
# Objectifs :
# - Upload / Liste / Détails / Soft-delete
# - Read : renvoie le fichier brut
# - Preview HTML dossier :
#     GET  /api/v1/admin/documents/{id}/preview/            -> index.html
#     GET  /api/v1/admin/documents/{id}/preview/{path}      -> assets
# - Preview-link :
#     POST /api/v1/admin/documents/{id}/preview-link        -> URL publique courte /api/d/<token>/view
#
# Règle :
# - HTML => stockage en dossier : PRIVATE_DOCS_PATH/<slug>/index.html
# - On packe l'HTML (extraction inline CSS/JS) au moment de l'upload
#
# Sécurité :
# - JWT admin (get_current_admin)
# - Anti path traversal
# - Headers no-store, nosniff
#
# NOUVEAU :
# - support du champ folder_id à l’upload
# - folder_id renvoyé dans les réponses document
# ============================================================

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
from pathlib import Path
from uuid import UUID

from ...core.database import get_db
from ...core.config import settings
from ...models.document import Document
from ...models.access_token import AccessToken
from ...models.folder import Folder
from .auth import get_current_admin
from ...models.admin_user import AdminUser
from ...services.html_packager import package_single_html_to_folder

router = APIRouter(prefix="/admin/documents", tags=["Documents"])


# =========================
# Response Models
# =========================
class DocumentResponse(BaseModel):
    id: str
    slug: str
    original_filename: str
    mime_type: str
    size: int
    uploaded_at: str
    is_active: bool

    # ========================================================
    # NOUVEAU : dossier de rattachement
    # - null => document à la racine
    # - uuid => document placé dans un dossier
    # ========================================================
    folder_id: Optional[str] = None


class DocumentListResponse(BaseModel):
    documents: List[DocumentResponse]
    total: int


# =========================
# Helpers
# =========================
def generate_slug(filename: str) -> str:
    """Génère un slug unique basé sur le nom + date + random."""
    name = os.path.splitext(filename)[0]
    base_slug = slugify(name) if name else "document"
    date_part = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    random_part = secrets.token_hex(4)
    return f"{base_slug}-{date_part}-{random_part}"


def _get_extension(filename: Optional[str]) -> str:
    """Retourne l'extension en minuscule (ex: '.pdf', '.html')."""
    if not filename:
        return ""
    return os.path.splitext(filename)[1].lower().strip()


def _guess_mime_from_extension(ext: str) -> Optional[str]:
    """Déduit un MIME type strict à partir de l'extension (garde-fou)."""
    mapping = {
        ".pdf": "application/pdf",
        ".txt": "text/plain",
        ".html": "text/html",
        ".htm": "text/html",
    }
    return mapping.get(ext)


def _abs_private_root() -> str:
    """Chemin absolu du storage privé."""
    return os.path.abspath(settings.PRIVATE_DOCS_PATH)


def _safe_join_private(*parts: str) -> str:
    """
    Join sécurisé dans PRIVATE_DOCS_PATH.
    Empêche la sortie du dossier via ../
    """
    base = _abs_private_root()
    candidate = os.path.abspath(os.path.join(base, *parts))

    if not (candidate == base or candidate.startswith(base + os.sep)):
        raise HTTPException(status_code=400, detail="Chemin invalide")

    return candidate


def _is_html_folder_document(doc: Document) -> bool:
    """HTML dossier si mime=text/html ET filename finit par /index.html."""
    return doc.mime_type == "text/html" and doc.filename.replace("\\", "/").endswith("/index.html")


async def _get_folder_if_exists(
    db: AsyncSession,
    folder_id: Optional[str],
) -> Optional[Folder]:
    """
    Vérifie qu’un folder_id existe si fourni.
    Retourne :
    - None si folder_id absent
    - l’objet Folder si trouvé
    - 404 si introuvable
    """
    if not folder_id:
        return None

    try:
        folder_uuid = UUID(folder_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="folder_id invalide")

    result = await db.execute(
        select(Folder).where(Folder.id == folder_uuid)
    )
    folder = result.scalar_one_or_none()

    if not folder:
        raise HTTPException(status_code=404, detail="Dossier introuvable")

    return folder


def _serialize_document(doc: Document) -> DocumentResponse:
    """
    Sérialise un document SQLAlchemy vers le schéma API.
    """
    return DocumentResponse(
        id=str(doc.id),
        slug=doc.slug,
        original_filename=doc.original_filename,
        mime_type=doc.mime_type,
        size=doc.size,
        uploaded_at=doc.uploaded_at.isoformat(),
        is_active=doc.is_active,
        folder_id=str(doc.folder_id) if doc.folder_id else None,
    )


# =========================
# Routes
# =========================
@router.post("", response_model=DocumentResponse)
async def upload_document(
    file: UploadFile = File(...),

    # ========================================================
    # NOUVEAU :
    # folder_id est optionnel et transmis en multipart/form-data
    # - null => upload à la racine
    # - uuid => upload dans un dossier
    # ========================================================
    folder_id: Optional[str] = Form(default=None),

    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
):
    """
    Upload admin :
    - Valide extension
    - MIME strict côté serveur
    - Taille max
    - Sauvegarde disque
    - Insert DB

    ✅ HTML :
    - stockage dossier <slug>/index.html
    - packaging : index.html + styles.css + app.js

    ✅ NOUVEAU :
    - rattachement optionnel à un dossier via folder_id
    """

    # ========================================================
    # Vérifier le dossier s'il est fourni
    # ========================================================
    folder = await _get_folder_if_exists(db, folder_id)

    # 1) Extension
    ext = _get_extension(file.filename)
    allowed_ext = {".pdf", ".txt", ".html", ".htm"}
    if ext not in allowed_ext:
        raise HTTPException(status_code=400, detail=f"Extension non autorisée: {ext or '(vide)'}")

    # 2) MIME strict
    guessed_mime = _guess_mime_from_extension(ext)
    if not guessed_mime:
        raise HTTPException(status_code=400, detail=f"Impossible de déterminer le type MIME pour {ext}")

    # 3) MIME autorisé
    if guessed_mime not in settings.ALLOWED_MIME_TYPES:
        raise HTTPException(status_code=400, detail=f"Type de fichier non autorisé: {guessed_mime}")

    # 4) Lire contenu
    content = await file.read()

    # 5) Taille max
    if len(content) > settings.MAX_FILE_SIZE:
        raise HTTPException(
            status_code=400,
            detail=f"Fichier trop volumineux (max {settings.MAX_FILE_SIZE / 1024 / 1024}MB)",
        )

    # 6) slug
    slug = generate_slug(file.filename or "document")

    # 7) Crée root privé
    os.makedirs(settings.PRIVATE_DOCS_PATH, exist_ok=True)

    # 7bis) Sauvegarde selon type
    if guessed_mime == "text/html":
        # HTML => dossier + packaging
        stored_rel_path = f"{slug}/index.html"
        abs_folder = _safe_join_private(slug)
        os.makedirs(abs_folder, exist_ok=True)

        package_single_html_to_folder(content=content, output_dir=Path(abs_folder))

    else:
        # fichier simple
        stored_rel_path = f"{slug}{ext}"
        abs_path = _safe_join_private(stored_rel_path)
        async with aiofiles.open(abs_path, "wb") as f:
            await f.write(content)

    # 8) Insert DB
    doc = Document(
        slug=slug,
        filename=stored_rel_path,
        original_filename=file.filename or stored_rel_path,
        mime_type=guessed_mime,
        size=len(content),

        # ====================================================
        # NOUVEAU :
        # si folder existe => on rattache le document
        # sinon folder_id reste NULL
        # ====================================================
        folder_id=folder.id if folder else None,
    )

    db.add(doc)
    await db.commit()
    await db.refresh(doc)

    return _serialize_document(doc)


@router.get("", response_model=DocumentListResponse)
async def list_documents(
    include_inactive: bool = False,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
):
    """Liste des documents (admin)."""
    query = select(Document)

    if not include_inactive:
        query = query.where(Document.is_active == True)  # noqa: E712

    query = query.order_by(Document.uploaded_at.desc())

    result = await db.execute(query)
    documents = result.scalars().all()

    count_query = select(func.count(Document.id))
    if not include_inactive:
        count_query = count_query.where(Document.is_active == True)  # noqa: E712

    count_result = await db.execute(count_query)
    total = count_result.scalar()

    return DocumentListResponse(
        documents=[_serialize_document(doc) for doc in documents],
        total=int(total or 0),
    )


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: str,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
):
    """Détail (admin)."""
    result = await db.execute(select(Document).where(Document.id == document_id))
    doc = result.scalar_one_or_none()

    if not doc:
        raise HTTPException(status_code=404, detail="Document non trouvé")

    return _serialize_document(doc)


@router.get("/{document_id}/read")
async def read_document(
    document_id: str,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
):
    """
    Read (admin) : renvoie le fichier brut.
    ⚠️ Pour HTML dossier, /read renvoie index.html mais les assets ne suivront pas.
    => Utiliser /preview/ pour HTML dynamique.
    """
    result = await db.execute(select(Document).where(Document.id == document_id))
    doc = result.scalar_one_or_none()

    if not doc:
        raise HTTPException(status_code=404, detail="Document non trouvé")
    if not doc.is_active:
        raise HTTPException(status_code=410, detail="Document désactivé")

    abs_path = _safe_join_private(doc.filename)
    if not os.path.exists(abs_path):
        raise HTTPException(status_code=404, detail="Fichier introuvable sur le serveur")

    return FileResponse(
        path=abs_path,
        media_type=doc.mime_type,
        filename=doc.original_filename,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma": "no-cache",
        },
    )


# =========================
# Preview HTML (dossier)
# =========================
@router.get("/{document_id}/preview/")
async def admin_preview_index(
    document_id: str,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
):
    """Sert index.html (URL finissant par / => chemins relatifs OK)."""
    result = await db.execute(select(Document).where(Document.id == document_id))
    doc = result.scalar_one_or_none()

    if not doc:
        raise HTTPException(status_code=404, detail="Document non trouvé")
    if not doc.is_active:
        raise HTTPException(status_code=410, detail="Document désactivé")
    if not _is_html_folder_document(doc):
        raise HTTPException(status_code=400, detail="Preview HTML non disponible pour ce document")

    abs_index = _safe_join_private(doc.filename)
    if not os.path.exists(abs_index):
        raise HTTPException(status_code=404, detail="Fichier introuvable sur le disque")

    return FileResponse(
        path=abs_index,
        media_type="text/html",
        filename="index.html",
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma": "no-cache",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/{document_id}/preview/{asset_path:path}")
async def admin_preview_asset(
    document_id: str,
    asset_path: str,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
):
    """Sert les assets d'un HTML dossier (css/js/images...)."""
    result = await db.execute(select(Document).where(Document.id == document_id))
    doc = result.scalar_one_or_none()

    if not doc:
        raise HTTPException(status_code=404, detail="Document non trouvé")
    if not doc.is_active:
        raise HTTPException(status_code=410, detail="Document désactivé")
    if not _is_html_folder_document(doc):
        raise HTTPException(status_code=400, detail="Preview HTML non disponible pour ce document")

    slug_dir = os.path.dirname(doc.filename).replace("\\", "/")
    base_dir = _safe_join_private(slug_dir)

    abs_asset = os.path.abspath(os.path.join(base_dir, asset_path))

    # anti traversal
    if not abs_asset.startswith(os.path.abspath(base_dir) + os.sep):
        raise HTTPException(status_code=400, detail="Chemin invalide")
    if not os.path.exists(abs_asset):
        raise HTTPException(status_code=404, detail="Asset introuvable")

    media_type, _ = mimetypes.guess_type(abs_asset)

    return FileResponse(
        path=abs_asset,
        media_type=media_type or "application/octet-stream",
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma": "no-cache",
            "X-Content-Type-Options": "nosniff",
        },
    )


# =========================
# Preview-link (admin -> public)
# =========================
@router.post("/{document_id}/preview-link")
async def create_preview_link(
    document_id: str,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
):
    """
    Crée un token public court (2 minutes, 1 usage) pour ouvrir le doc en nouvel onglet,
    sans dépendre d'un header Authorization (window.open ne l'envoie pas).
    """
    result = await db.execute(select(Document).where(Document.id == document_id))
    doc = result.scalar_one_or_none()

    if not doc:
        raise HTTPException(status_code=404, detail="Document non trouvé")
    if not doc.is_active:
        raise HTTPException(status_code=410, detail="Document désactivé")

    token_value = secrets.token_urlsafe(32)
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=2)

    access_token = AccessToken(
        token=token_value,
        document_id=doc.id,
        expires_at=expires_at,
        max_usage=1,
        usage_count=0,
        used=False,
    )

    db.add(access_token)
    await db.commit()

    preview_url = f"/api/d/{token_value}/view"

    return {"preview_url": preview_url, "expires_at": expires_at.isoformat()}


@router.delete("/{document_id}")
async def delete_document(
    document_id: str,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
):
    """Soft delete (admin)."""
    result = await db.execute(select(Document).where(Document.id == document_id))
    doc = result.scalar_one_or_none()

    if not doc:
        raise HTTPException(status_code=404, detail="Document non trouvé")

    doc.is_active = False
    await db.commit()

    return {"message": "Document désactivé avec succès"}