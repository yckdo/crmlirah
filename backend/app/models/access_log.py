from sqlalchemy import Column, String, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from datetime import datetime, timezone
import uuid
from ..core.database import Base


class AccessLog(Base):
    """Journal des accès aux documents"""
    __tablename__ = 'access_logs'
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    token_id = Column(UUID(as_uuid=True), ForeignKey('access_tokens.id'), nullable=True)
    document_id = Column(UUID(as_uuid=True), ForeignKey('documents.id'), nullable=False)
    ip_address = Column(String(50), nullable=True)
    user_agent = Column(String(500), nullable=True)
    status = Column(String(50), nullable=False)  # success, expired, maxed, invalid
    accessed_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
