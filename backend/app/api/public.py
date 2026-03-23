"""
Public Routes - CRM LIRAH
Accès public aux documents via tokens
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from datetime import datetime, timezone
import os

from ..core.database import get_db
from ..core.config import settings
from ..models.document import Document
from ..models.access_token import AccessToken
from ..models.access_log import AccessLog

router = APIRouter(prefix="/public", tags=["Public"])


def _abs_private_root() -> str:
    return os.path.abspath(settings.PRIVATE_DOCS_PATH)


def _safe_join_private(*parts: str) -> str:
    base = _abs_private_root()
    candidate = os.path.abspath(os.path.join(base, *parts))
    if not (candidate == base or candidate.startswith(base + os.sep)):
        raise HTTPException(status_code=400, detail="Chemin invalide")
    return candidate


@router.get("/d/{token}")
async def access_document(
    token: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Accès public à un document via token"""
    # Trouver le token
    result = await db.execute(
        select(AccessToken).where(AccessToken.token == token)
    )
    access_token = result.scalar_one_or_none()

    ip_address = request.client.host if request.client else None
    user_agent = request.headers.get("User-Agent", "")[:500]

    if not access_token:
        # Log accès invalide
        log = AccessLog(
            document_id=None,
            ip_address=ip_address,
            user_agent=user_agent,
            status="invalid"
        )
        db.add(log)
        await db.commit()
        raise HTTPException(status_code=404, detail="Lien invalide")

    # Vérifier expiration
    if access_token.expires_at < datetime.now(timezone.utc):
        log = AccessLog(
            token_id=access_token.id,
            document_id=access_token.document_id,
            ip_address=ip_address,
            user_agent=user_agent,
            status="expired"
        )
        db.add(log)
        await db.commit()
        raise HTTPException(status_code=410, detail="Lien expiré")

    # Vérifier usage max
    if access_token.usage_count >= access_token.max_usage:
        log = AccessLog(
            token_id=access_token.id,
            document_id=access_token.document_id,
            ip_address=ip_address,
            user_agent=user_agent,
            status="maxed"
        )
        db.add(log)
        await db.commit()
        raise HTTPException(status_code=410, detail="Nombre d'accès maximum atteint")

    # Récupérer le document
    result = await db.execute(
        select(Document).where(Document.id == access_token.document_id)
    )
    doc = result.scalar_one_or_none()

    if not doc or not doc.is_active:
        raise HTTPException(status_code=404, detail="Document non disponible")

    abs_path = _safe_join_private(doc.filename)
    if not os.path.exists(abs_path):
        raise HTTPException(status_code=404, detail="Fichier introuvable")

    # Incrémenter le compteur
    access_token.usage_count += 1
    if access_token.usage_count >= access_token.max_usage:
        access_token.used = True

    # Logger l'accès
    log = AccessLog(
        token_id=access_token.id,
        document_id=access_token.document_id,
        ip_address=ip_address,
        user_agent=user_agent,
        status="success"
    )
    db.add(log)
    await db.commit()

    return FileResponse(
        path=abs_path,
        media_type=doc.mime_type,
        filename=doc.original_filename,
        headers={"Cache-Control": "no-store"},
    )


@router.get("/d/{token}/info")
async def get_document_info(
    token: str,
    db: AsyncSession = Depends(get_db),
):
    """Infos sur un document partagé (sans télécharger)"""
    result = await db.execute(
        select(AccessToken).where(AccessToken.token == token)
    )
    access_token = result.scalar_one_or_none()

    if not access_token:
        raise HTTPException(status_code=404, detail="Lien invalide")

    if access_token.expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=410, detail="Lien expiré")

    if access_token.usage_count >= access_token.max_usage:
        raise HTTPException(status_code=410, detail="Nombre d'accès maximum atteint")

    result = await db.execute(
        select(Document).where(Document.id == access_token.document_id)
    )
    doc = result.scalar_one_or_none()

    if not doc or not doc.is_active:
        raise HTTPException(status_code=404, detail="Document non disponible")

    return {
        "filename": doc.original_filename,
        "mime_type": doc.mime_type,
        "size": doc.size,
        "remaining_access": access_token.max_usage - access_token.usage_count,
        "expires_at": access_token.expires_at.isoformat(),
    }
