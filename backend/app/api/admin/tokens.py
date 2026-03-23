from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime, timezone, timedelta
import secrets

from ...core.database import get_db
from ...models.access_token import AccessToken
from ...models.authorization import Authorization, AuthorizationStatus
from ...models.document import Document
from .auth import get_current_admin
from ...models.admin_user import AdminUser


# ============================================================
# Router
# ============================================================
router = APIRouter(prefix="/admin/tokens", tags=["Tokens"])


# ============================================================
# Payload de création
# ============================================================
# Nouveau fonctionnement :
# - authorization_id : choisi par l'utilisateur
# - expires_days : saisi par l'utilisateur
# - max_usage : fixé côté backend à 10000
# ============================================================
class TokenCreate(BaseModel):
    authorization_id: str
    expires_days: int = Field(..., ge=1, le=365)

    # ========================================================
    # SUPPRIMÉ : max_usage saisi par l'utilisateur
    # max_usage est désormais fixé côté backend
    # ========================================================
    # max_usage: int = 10000  # 1, 2 or 3


class TokenResponse(BaseModel):
    id: str
    authorization_id: str
    document_id: str
    token: str
    url: str
    expires_at: str
    max_usage: int
    usage_count: int
    used: bool
    created_at: str
    recipient_name: Optional[str] = None
    document_name: Optional[str] = None


class TokenListResponse(BaseModel):
    tokens: List[TokenResponse]
    total: int


def generate_secure_token() -> str:
    """Generate a secure random token"""
    return secrets.token_urlsafe(32)


@router.post("", response_model=TokenResponse)
async def create_token(
    request: TokenCreate,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin)
):
    # ========================================================
    # SUPPRIMÉ : ancienne validation en heures
    # Cette condition ne servait à rien car 48 était codé en dur
    # ========================================================
    # if 48 not in [1, 12, 24, 36, 48]:
    #     raise HTTPException(
    #         status_code=status.HTTP_400_BAD_REQUEST,
    #         detail="Durée d'expiration invalide. Utilisez 1 ou 48 heures"
    #     )

    # ========================================================
    # Nouveau : validation explicite du nombre de jours
    # ========================================================
    if request.expires_days < 1 or request.expires_days > 365:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Durée d'expiration invalide. Entrez un nombre de jours entre 1 et 365"
        )

    # ========================================================
    # max_usage fixé côté backend
    # ========================================================
    fixed_max_usage = 10000

    # ========================================================
    # SUPPRIMÉ : ancienne validation de max_usage venant du front
    # ========================================================
    # if request.max_usage not in [10000]:
    #     raise HTTPException(
    #         status_code=status.HTTP_400_BAD_REQUEST,
    #         detail="Nombre d'utilisations invalide. Utilisez 10000"
    #     )

    # ========================================================
    # Vérifier que l'autorisation existe et est approuvée
    # ========================================================
    result = await db.execute(
        select(Authorization, Document)
        .join(Document, Authorization.document_id == Document.id)
        .where(
            Authorization.id == request.authorization_id,
            Authorization.status == AuthorizationStatus.APPROVED
        )
    )

    row = result.first()

    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Autorisation non trouvée ou non approuvée"
        )

    auth, doc = row

    # ========================================================
    # Vérifier que le document est actif
    # ========================================================
    if not doc.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Le document associé n'est plus actif"
        )

    # ========================================================
    # Génération du token
    # ========================================================
    token_str = generate_secure_token()

    # ========================================================
    # Nouveau : expiration variable en jours
    # ========================================================
    expires_at = datetime.now(timezone.utc) + timedelta(days=request.expires_days)

    # ========================================================
    # SUPPRIMÉ : ancienne expiration fixe à 48h
    # ========================================================
    # expires_at = datetime.now(timezone.utc) + timedelta(hours=48)

    token = AccessToken(
        authorization_id=auth.id,
        document_id=doc.id,
        token=token_str,
        expires_at=expires_at,
        max_usage=fixed_max_usage
    )

    # ========================================================
    # SUPPRIMÉ : ancienne affectation depuis le front
    # ========================================================
    # max_usage=request.max_usage

    db.add(token)
    await db.commit()
    await db.refresh(token)

    return TokenResponse(
        id=str(token.id),
        authorization_id=str(token.authorization_id),
        document_id=str(token.document_id),
        token=token.token,
        url=f"/d/{token.token}",
        expires_at=token.expires_at.isoformat(),
        max_usage=token.max_usage,
        usage_count=token.usage_count,
        used=token.used,
        created_at=token.created_at.isoformat(),
        recipient_name=f"{auth.first_name} {auth.last_name}",
        document_name=doc.original_filename
    )


@router.get("", response_model=TokenListResponse)
async def list_tokens(
    active_only: bool = False,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin)
):
    query = (
        select(AccessToken, Authorization, Document)
        .join(Authorization, AccessToken.authorization_id == Authorization.id)
        .join(Document, AccessToken.document_id == Document.id)
    )

    if active_only:
        now = datetime.now(timezone.utc)
        query = query.where(
            AccessToken.expires_at > now,
            AccessToken.usage_count < AccessToken.max_usage
        )

    query = query.order_by(AccessToken.created_at.desc())

    result = await db.execute(query)
    rows = result.all()

    # ========================================================
    # Compteur total
    # ========================================================
    count_query = select(func.count(AccessToken.id))

    if active_only:
        now = datetime.now(timezone.utc)
        count_query = count_query.where(
            AccessToken.expires_at > now,
            AccessToken.usage_count < AccessToken.max_usage
        )

    count_result = await db.execute(count_query)
    total = count_result.scalar()

    return TokenListResponse(
        tokens=[
            TokenResponse(
                id=str(token.id),
                authorization_id=str(token.authorization_id),
                document_id=str(token.document_id),
                token=token.token,
                url=f"/d/{token.token}",
                expires_at=token.expires_at.isoformat(),
                max_usage=token.max_usage,
                usage_count=token.usage_count,
                used=token.used,
                created_at=token.created_at.isoformat(),
                recipient_name=f"{auth.first_name} {auth.last_name}",
                document_name=doc.original_filename
            )
            for token, auth, doc in rows
        ],
        total=total
    )


@router.delete("/{token_id}")
async def revoke_token(
    token_id: str,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin)
):
    result = await db.execute(
        select(AccessToken).where(AccessToken.id == token_id)
    )
    token = result.scalar_one_or_none()

    if not token:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Token non trouvé"
        )

    # ========================================================
    # Révocation :
    # - expiration immédiate
    # - marquage comme utilisé
    # ========================================================
    token.expires_at = datetime.now(timezone.utc)
    token.used = True

    await db.commit()

    return {"message": "Token révoqué avec succès"}