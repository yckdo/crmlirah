from sqlalchemy import Column, String, DateTime, ForeignKey, Enum
from sqlalchemy.dialects.postgresql import UUID
from datetime import datetime, timezone
import uuid
import enum
from ..core.database import Base

class AccessStatus(str, enum.Enum):
    SUCCESS = 'success'
    EXPIRED = 'expired'
    INVALID = 'invalid'
    MAXED = 'maxed'

class AccessLog(Base):
    __tablename__ = 'access_logs'
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    token_id = Column(UUID(as_uuid=True), ForeignKey('access_tokens.id'), nullable=True)
    ip_address = Column(String(50), nullable=True)
    user_agent = Column(String(500), nullable=True)
    status = Column(Enum(AccessStatus), default=AccessStatus.SUCCESS)
    accessed_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
