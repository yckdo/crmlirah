from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from pydantic import BaseModel
from datetime import datetime, timezone, timedelta

from ...core.database import get_db
from ...models.document import Document
from ...models.authorization import Authorization, AuthorizationStatus
from ...models.access_token import AccessToken
from ...models.access_log import AccessLog, AccessStatus
from .auth import get_current_admin
from ...models.admin_user import AdminUser

router = APIRouter(prefix="/admin/stats", tags=["Statistiques"])

class StatsResponse(BaseModel):
    total_documents: int
    active_documents: int
    total_authorizations: int
    pending_authorizations: int
    approved_authorizations: int
    rejected_authorizations: int
    total_tokens: int
    active_tokens: int
    total_accesses: int
    successful_accesses: int
    failed_accesses: int
    recent_accesses: list

@router.get("", response_model=StatsResponse)
async def get_stats(
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin)
):
    now = datetime.now(timezone.utc)
    
    # Documents stats
    total_docs = await db.execute(select(func.count(Document.id)))
    active_docs = await db.execute(
        select(func.count(Document.id)).where(Document.is_active == True)
    )
    
    # Authorizations stats
    total_auths = await db.execute(select(func.count(Authorization.id)))
    pending_auths = await db.execute(
        select(func.count(Authorization.id)).where(Authorization.status == AuthorizationStatus.PENDING)
    )
    approved_auths = await db.execute(
        select(func.count(Authorization.id)).where(Authorization.status == AuthorizationStatus.APPROVED)
    )
    rejected_auths = await db.execute(
        select(func.count(Authorization.id)).where(Authorization.status == AuthorizationStatus.REJECTED)
    )
    
    # Tokens stats
    total_tokens = await db.execute(select(func.count(AccessToken.id)))
    active_tokens = await db.execute(
        select(func.count(AccessToken.id)).where(
            AccessToken.expires_at > now,
            AccessToken.usage_count < AccessToken.max_usage
        )
    )
    
    # Access logs stats
    total_accesses = await db.execute(select(func.count(AccessLog.id)))
    successful_accesses = await db.execute(
        select(func.count(AccessLog.id)).where(AccessLog.status == AccessStatus.SUCCESS)
    )
    failed_accesses = await db.execute(
        select(func.count(AccessLog.id)).where(AccessLog.status != AccessStatus.SUCCESS)
    )
    
    # Recent accesses (last 7 days)
    seven_days_ago = now - timedelta(days=7)
    recent_query = (
        select(
            func.date(AccessLog.accessed_at).label('date'),
            func.count(AccessLog.id).label('count')
        )
        .where(AccessLog.accessed_at >= seven_days_ago)
        .group_by(func.date(AccessLog.accessed_at))
        .order_by(func.date(AccessLog.accessed_at))
    )
    recent_result = await db.execute(recent_query)
    recent_data = [{"date": str(row.date), "count": row.count} for row in recent_result]
    
    return StatsResponse(
        total_documents=total_docs.scalar() or 0,
        active_documents=active_docs.scalar() or 0,
        total_authorizations=total_auths.scalar() or 0,
        pending_authorizations=pending_auths.scalar() or 0,
        approved_authorizations=approved_auths.scalar() or 0,
        rejected_authorizations=rejected_auths.scalar() or 0,
        total_tokens=total_tokens.scalar() or 0,
        active_tokens=active_tokens.scalar() or 0,
        total_accesses=total_accesses.scalar() or 0,
        successful_accesses=successful_accesses.scalar() or 0,
        failed_accesses=failed_accesses.scalar() or 0,
        recent_accesses=recent_data
    )
