from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime, timezone

from ...core.database import get_db
from ...models.access_log import AccessLog, AccessStatus
from ...models.access_token import AccessToken
from ...models.authorization import Authorization
from ...models.document import Document
from .auth import get_current_admin
from ...models.admin_user import AdminUser

router = APIRouter(prefix="/admin/logs", tags=["Logs"])

class LogResponse(BaseModel):
    id: str
    token_id: Optional[str]
    ip_address: Optional[str]
    user_agent: Optional[str]
    status: str
    accessed_at: str
    recipient_name: Optional[str] = None
    document_name: Optional[str] = None

class LogListResponse(BaseModel):
    logs: List[LogResponse]
    total: int

@router.get("", response_model=LogListResponse)
async def list_logs(
    status_filter: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin)
):
    query = (
        select(AccessLog, AccessToken, Authorization, Document)
        .outerjoin(AccessToken, AccessLog.token_id == AccessToken.id)
        .outerjoin(Authorization, AccessToken.authorization_id == Authorization.id)
        .outerjoin(Document, AccessToken.document_id == Document.id)
    )
    
    if status_filter:
        try:
            status_enum = AccessStatus(status_filter)
            query = query.where(AccessLog.status == status_enum)
        except ValueError:
            pass
    
    query = query.order_by(AccessLog.accessed_at.desc()).offset(offset).limit(limit)
    
    result = await db.execute(query)
    rows = result.all()
    
    # Get total count
    count_query = select(func.count(AccessLog.id))
    if status_filter:
        try:
            status_enum = AccessStatus(status_filter)
            count_query = count_query.where(AccessLog.status == status_enum)
        except ValueError:
            pass
    count_result = await db.execute(count_query)
    total = count_result.scalar()
    
    return LogListResponse(
        logs=[
            LogResponse(
                id=str(log.id),
                token_id=str(log.token_id) if log.token_id else None,
                ip_address=log.ip_address,
                user_agent=log.user_agent,
                status=log.status.value,
                accessed_at=log.accessed_at.isoformat(),
                recipient_name=f"{auth.first_name} {auth.last_name}" if auth else None,
                document_name=doc.original_filename if doc else None
            )
            for log, token, auth, doc in rows
        ],
        total=total
    )
