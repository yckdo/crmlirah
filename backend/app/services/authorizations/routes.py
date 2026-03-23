"""
Authorizations Service - CRM LIRAH
Gestion des autorisations de consultation
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime, timezone

from ...core.database import get_db
from ...models.authorization import Authorization, AuthorizationStatus
from ...models.document import Document
from ...models.user import User, UserRole
from ..auth.routes import get_current_user, require_roles

router = APIRouter(prefix="/authorizations", tags=["Autorisations"])


# ============================================================
# Schemas
# ============================================================
class AuthorizationCreate(BaseModel):
    document_id: str
    first_name: str
    last_name: str
    email: Optional[str] = None


class AuthorizationUpdate(BaseModel):
    status: str  # 'approved' ou 'rejected'


class AuthorizationResponse(BaseModel):
    id: str
    document_id: str
    document_name: Optional[str] = None
    first_name: str
    last_name: str
    email: Optional[str] = None
    status: str
    created_at: str
    approved_at: Optional[str] = None
    approved_by: Optional[str] = None


class AuthorizationListResponse(BaseModel):
    authorizations: List[AuthorizationResponse]
    total: int


# ============================================================
# Routes
# ============================================================
@router.post("", response_model=AuthorizationResponse)
async def create_authorization(
    request: AuthorizationCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    """Créer une nouvelle autorisation"""
    # Vérifier document
    result = await db.execute(
        select(Document).where(
            Document.id == request.document_id,
            Document.is_active == True
        )
    )
    doc = result.scalar_one_or_none()

    if not doc:
        raise HTTPException(status_code=404, detail="Document non trouvé ou inactif")

    auth = Authorization(
        document_id=doc.id,
        first_name=request.first_name,
        last_name=request.last_name,
        email=request.email,
        status=AuthorizationStatus.PENDING
    )

    db.add(auth)
    await db.commit()
    await db.refresh(auth)

    return AuthorizationResponse(
        id=str(auth.id),
        document_id=str(auth.document_id),
        document_name=doc.original_filename,
        first_name=auth.first_name,
        last_name=auth.last_name,
        email=auth.email,
        status=auth.status.value,
        created_at=auth.created_at.isoformat(),
        approved_at=auth.approved_at.isoformat() if auth.approved_at else None,
        approved_by=str(auth.approved_by) if auth.approved_by else None
    )


@router.get("", response_model=AuthorizationListResponse)
async def list_authorizations(
    status_filter: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    """Liste des autorisations"""
    query = select(Authorization, Document).join(
        Document, Authorization.document_id == Document.id
    )

    if status_filter:
        try:
            status_enum = AuthorizationStatus(status_filter)
            query = query.where(Authorization.status == status_enum)
        except ValueError:
            pass

    query = query.order_by(Authorization.created_at.desc())
    result = await db.execute(query)
    rows = result.all()

    return AuthorizationListResponse(
        authorizations=[
            AuthorizationResponse(
                id=str(auth.id),
                document_id=str(auth.document_id),
                document_name=doc.original_filename,
                first_name=auth.first_name,
                last_name=auth.last_name,
                email=auth.email,
                status=auth.status.value,
                created_at=auth.created_at.isoformat(),
                approved_at=auth.approved_at.isoformat() if auth.approved_at else None,
                approved_by=str(auth.approved_by) if auth.approved_by else None
            )
            for auth, doc in rows
        ],
        total=len(rows)
    )


@router.get("/{authorization_id}", response_model=AuthorizationResponse)
async def get_authorization(
    authorization_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    """Détail d'une autorisation"""
    result = await db.execute(
        select(Authorization, Document)
        .join(Document, Authorization.document_id == Document.id)
        .where(Authorization.id == authorization_id)
    )
    row = result.first()

    if not row:
        raise HTTPException(status_code=404, detail="Autorisation non trouvée")

    auth, doc = row

    return AuthorizationResponse(
        id=str(auth.id),
        document_id=str(auth.document_id),
        document_name=doc.original_filename,
        first_name=auth.first_name,
        last_name=auth.last_name,
        email=auth.email,
        status=auth.status.value,
        created_at=auth.created_at.isoformat(),
        approved_at=auth.approved_at.isoformat() if auth.approved_at else None,
        approved_by=str(auth.approved_by) if auth.approved_by else None
    )


@router.patch("/{authorization_id}", response_model=AuthorizationResponse)
async def update_authorization(
    authorization_id: str,
    request: AuthorizationUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(UserRole.ADMIN, UserRole.DIRECTEUR))
):
    """Approuver ou rejeter une autorisation"""
    result = await db.execute(
        select(Authorization, Document)
        .join(Document, Authorization.document_id == Document.id)
        .where(Authorization.id == authorization_id)
    )
    row = result.first()

    if not row:
        raise HTTPException(status_code=404, detail="Autorisation non trouvée")

    auth, doc = row

    if auth.status != AuthorizationStatus.PENDING:
        raise HTTPException(status_code=400, detail="Seules les autorisations en attente peuvent être modifiées")

    try:
        new_status = AuthorizationStatus(request.status)
    except ValueError:
        raise HTTPException(status_code=400, detail="Statut invalide")

    if new_status not in [AuthorizationStatus.APPROVED, AuthorizationStatus.REJECTED]:
        raise HTTPException(status_code=400, detail="Utilisez 'approved' ou 'rejected'")

    auth.status = new_status
    if new_status == AuthorizationStatus.APPROVED:
        auth.approved_at = datetime.now(timezone.utc)
        auth.approved_by = user.id

    await db.commit()
    await db.refresh(auth)

    return AuthorizationResponse(
        id=str(auth.id),
        document_id=str(auth.document_id),
        document_name=doc.original_filename,
        first_name=auth.first_name,
        last_name=auth.last_name,
        email=auth.email,
        status=auth.status.value,
        created_at=auth.created_at.isoformat(),
        approved_at=auth.approved_at.isoformat() if auth.approved_at else None,
        approved_by=str(auth.approved_by) if auth.approved_by else None
    )


@router.delete("/{authorization_id}")
async def delete_authorization(
    authorization_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(UserRole.ADMIN))
):
    """Supprimer une autorisation"""
    result = await db.execute(
        select(Authorization).where(Authorization.id == authorization_id)
    )
    auth = result.scalar_one_or_none()

    if not auth:
        raise HTTPException(status_code=404, detail="Autorisation non trouvée")

    await db.delete(auth)
    await db.commit()

    return {"message": "Autorisation supprimée avec succès"}
