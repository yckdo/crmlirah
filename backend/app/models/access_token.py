from sqlalchemy import Column, String, Boolean, DateTime, Integer, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from datetime import datetime, timezone
import uuid
from ..core.database import Base


class AccessToken(Base):
    """Token d'accès temporaire pour documents"""
    __tablename__ = 'access_tokens'
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    token = Column(String(255), unique=True, nullable=False, index=True)
    document_id = Column(UUID(as_uuid=True), ForeignKey('documents.id'), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    max_usage = Column(Integer, default=1)
    usage_count = Column(Integer, default=0)
    used = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    created_by = Column(UUID(as_uuid=True), ForeignKey('users.id'), nullable=True)
