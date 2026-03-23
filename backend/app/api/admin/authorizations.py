from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime, timezone

from ...core.database import get_db
from ...models.authorization import Authorization, AuthorizationStatus
from ...models.document import Document
from .auth import get_current_admin
from ...models.admin_user import AdminUser

# ============================================================
# Router
# ============================================================
router = APIRouter(prefix="/admin/authorizations", tags=["Autorisations"])


# ============================================================
# Schemas
# ============================================================

class AuthorizationCreate(BaseModel):
    """
    Données attendues pour créer une autorisation.

    IMPORTANT :
    - On ne demande plus l'email au frontend
    - Le champ existe toujours en base, mais il est masqué côté API
    """
    document_id: str
    first_name: str
    last_name: str


class AuthorizationUpdate(BaseModel):
    """
    Données attendues pour mettre à jour une autorisation.
    """
    status: str  # 'approved' ou 'rejected'


class AuthorizationResponse(BaseModel):
    """
    Réponse renvoyée au frontend.

    IMPORTANT :
    - On ne renvoie plus l'email
    - Le champ reste stocké en base si besoin futur
    """
    id: str
    document_id: str
    document_name: Optional[str] = None
    first_name: str
    last_name: str
    status: str
    created_at: str
    approved_at: Optional[str] = None
    approved_by: Optional[str] = None


class AuthorizationListResponse(BaseModel):
    """
    Réponse liste paginée/simple pour les autorisations.
    """
    authorizations: List[AuthorizationResponse]
    total: int


# ============================================================
# Create authorization
# ============================================================

@router.post("", response_model=AuthorizationResponse)
async def create_authorization(
    request: AuthorizationCreate,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin)
):
    """
    Crée une nouvelle autorisation de consultation.

    Comportement :
    - Vérifie que le document existe et est actif
    - Crée une autorisation en statut PENDING
    - N'utilise plus l'email dans la requête
    """

    # Vérifie que le document existe et qu'il est actif
    result = await db.execute(
        select(Document).where(
            Document.id == request.document_id,
            Document.is_active == True
        )
    )
    doc = result.scalar_one_or_none()

    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document non trouvé ou inactif"
        )

    # Création de l'autorisation
    # IMPORTANT :
    # - On ne renseigne plus email depuis le frontend
    # - Le champ email reste en base, mais n'est pas utilisé ici
    auth = Authorization(
        document_id=doc.id,
        first_name=request.first_name,
        last_name=request.last_name,
        status=AuthorizationStatus.PENDING
    )

    db.add(auth)
    await db.commit()
    await db.refresh(auth)

    # Réponse API sans email
    return AuthorizationResponse(
        id=str(auth.id),
        document_id=str(auth.document_id),
        document_name=doc.original_filename,
        first_name=auth.first_name,
        last_name=auth.last_name,
        status=auth.status.value,
        created_at=auth.created_at.isoformat(),
        approved_at=auth.approved_at.isoformat() if auth.approved_at else None,
        approved_by=str(auth.approved_by) if auth.approved_by else None
    )


# ============================================================
# List authorizations
# ============================================================

@router.get("", response_model=AuthorizationListResponse)
async def list_authorizations(
    status_filter: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin)
):
    """
    Liste les autorisations avec filtre optionnel par statut.
    """

    # Requête principale avec jointure document
    query = select(Authorization, Document).join(
        Document,
        Authorization.document_id == Document.id
    )

    # Filtre optionnel par statut
    if status_filter:
        try:
            status_enum = AuthorizationStatus(status_filter)
            query = query.where(Authorization.status == status_enum)
        except ValueError:
            # Si le filtre est invalide, on ignore simplement
            pass

    # Tri du plus récent au plus ancien
    query = query.order_by(Authorization.created_at.desc())

    result = await db.execute(query)
    rows = result.all()

    # Requête de count séparée
    count_query = select(func.count(Authorization.id))

    if status_filter:
        try:
            status_enum = AuthorizationStatus(status_filter)
            count_query = count_query.where(Authorization.status == status_enum)
        except ValueError:
            pass

    count_result = await db.execute(count_query)
    total = count_result.scalar()

    # Réponse API sans email
    return AuthorizationListResponse(
        authorizations=[
            AuthorizationResponse(
                id=str(auth.id),
                document_id=str(auth.document_id),
                document_name=doc.original_filename,
                first_name=auth.first_name,
                last_name=auth.last_name,
                status=auth.status.value,
                created_at=auth.created_at.isoformat(),
                approved_at=auth.approved_at.isoformat() if auth.approved_at else None,
                approved_by=str(auth.approved_by) if auth.approved_by else None
            )
            for auth, doc in rows
        ],
        total=total
    )


# ============================================================
# Get one authorization
# ============================================================

@router.get("/{authorization_id}", response_model=AuthorizationResponse)
async def get_authorization(
    authorization_id: str,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin)
):
    """
    Récupère une autorisation unique par son ID.
    """

    result = await db.execute(
        select(Authorization, Document)
        .join(Document, Authorization.document_id == Document.id)
        .where(Authorization.id == authorization_id)
    )
    row = result.first()

    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Autorisation non trouvée"
        )

    auth, doc = row

    # Réponse API sans email
    return AuthorizationResponse(
        id=str(auth.id),
        document_id=str(auth.document_id),
        document_name=doc.original_filename,
        first_name=auth.first_name,
        last_name=auth.last_name,
        status=auth.status.value,
        created_at=auth.created_at.isoformat(),
        approved_at=auth.approved_at.isoformat() if auth.approved_at else None,
        approved_by=str(auth.approved_by) if auth.approved_by else None
    )


# ============================================================
# Update authorization
# ============================================================

@router.patch("/{authorization_id}", response_model=AuthorizationResponse)
async def update_authorization(
    authorization_id: str,
    request: AuthorizationUpdate,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin)
):
    """
    Met à jour le statut d'une autorisation.

    Règles :
    - Seules les autorisations PENDING peuvent être modifiées
    - Seuls les statuts APPROVED ou REJECTED sont autorisés
    """

    result = await db.execute(
        select(Authorization, Document)
        .join(Document, Authorization.document_id == Document.id)
        .where(Authorization.id == authorization_id)
    )
    row = result.first()

    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Autorisation non trouvée"
        )

    auth, doc = row

    # Vérifie que l'autorisation est encore modifiable
    if auth.status != AuthorizationStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Seules les autorisations en attente peuvent être modifiées"
        )

    # Vérifie que le nouveau statut est valide
    try:
        new_status = AuthorizationStatus(request.status)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Statut invalide. Utilisez 'approved' ou 'rejected'"
        )

    if new_status not in [AuthorizationStatus.APPROVED, AuthorizationStatus.REJECTED]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Statut invalide. Utilisez 'approved' ou 'rejected'"
        )

    # Mise à jour du statut
    auth.status = new_status

    # Si approuvée, on trace la date et l'admin approbateur
    if new_status == AuthorizationStatus.APPROVED:
        auth.approved_at = datetime.now(timezone.utc)
        auth.approved_by = admin.id

    await db.commit()
    await db.refresh(auth)

    # Réponse API sans email
    return AuthorizationResponse(
        id=str(auth.id),
        document_id=str(auth.document_id),
        document_name=doc.original_filename,
        first_name=auth.first_name,
        last_name=auth.last_name,
        status=auth.status.value,
        created_at=auth.created_at.isoformat(),
        approved_at=auth.approved_at.isoformat() if auth.approved_at else None,
        approved_by=str(auth.approved_by) if auth.approved_by else None
    )