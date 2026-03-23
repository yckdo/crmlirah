"""
Stats Service - CRM LIRAH
Statistiques et tableau de bord
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from pydantic import BaseModel
from typing import List

from ..core.database import get_db
from ..models.document import Document
from ..models.authorization import Authorization, AuthorizationStatus
from ..models.access_log import AccessLog
from ..models.user import User, UserRole
from ..services.auth.routes import get_current_user

router = APIRouter(prefix="/stats", tags=["Statistiques"])


class StatsResponse(BaseModel):
    total_documents: int
    total_users: int
    pending_authorizations: int
    approved_authorizations: int
    recent_access_count: int
    documents_by_type: List[dict]


@router.get("", response_model=StatsResponse)
async def get_stats(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    """Statistiques générales du CRM"""
    # Total documents actifs
    docs_result = await db.execute(
        select(func.count(Document.id)).where(Document.is_active == True)
    )
    total_docs = docs_result.scalar() or 0

    # Total utilisateurs actifs
    users_result = await db.execute(
        select(func.count(User.id)).where(User.is_active == True)
    )
    total_users = users_result.scalar() or 0

    # Autorisations en attente
    pending_result = await db.execute(
        select(func.count(Authorization.id)).where(
            Authorization.status == AuthorizationStatus.PENDING
        )
    )
    pending = pending_result.scalar() or 0

    # Autorisations approuvées
    approved_result = await db.execute(
        select(func.count(Authorization.id)).where(
            Authorization.status == AuthorizationStatus.APPROVED
        )
    )
    approved = approved_result.scalar() or 0

    # Accès récents (dernières 24h)
    from datetime import datetime, timezone, timedelta
    yesterday = datetime.now(timezone.utc) - timedelta(days=1)
    access_result = await db.execute(
        select(func.count(AccessLog.id)).where(
            AccessLog.accessed_at >= yesterday,
            AccessLog.status == "success"
        )
    )
    recent_access = access_result.scalar() or 0

    # Documents par type
    mime_result = await db.execute(
        select(Document.mime_type, func.count(Document.id))
        .where(Document.is_active == True)
        .group_by(Document.mime_type)
    )
    docs_by_type = [
        {"type": row[0], "count": row[1]}
        for row in mime_result.all()
    ]

    return StatsResponse(
        total_documents=total_docs,
        total_users=total_users,
        pending_authorizations=pending,
        approved_authorizations=approved,
        recent_access_count=recent_access,
        documents_by_type=docs_by_type
    )


@router.get("/logs")
async def get_access_logs(
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    """Derniers logs d'accès"""
    result = await db.execute(
        select(AccessLog)
        .order_by(AccessLog.accessed_at.desc())
        .limit(limit)
    )
    logs = result.scalars().all()

    return {
        "logs": [
            {
                "id": str(log.id),
                "document_id": str(log.document_id) if log.document_id else None,
                "ip_address": log.ip_address,
                "status": log.status,
                "accessed_at": log.accessed_at.isoformat()
            }
            for log in logs
        ],
        "total": len(logs)
    }
