from sqlalchemy import Column, String, Boolean, DateTime, Integer, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
import uuid

from ..core.database import Base

# ============================================================
# GED LIRAH — Document Model
# ============================================================
# Note :
# - filename peut être :
#   - "slug.pdf"
#   - "slug/index.html" (HTML en dossier)
#
# NOUVEAU :
# - folder_id permet de rattacher un document à un dossier
# ============================================================

class Document(Base):
    __tablename__ = "documents"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    slug = Column(String(255), unique=True, nullable=False)
    filename = Column(String(255), nullable=False)
    original_filename = Column(String(255), nullable=False)
    mime_type = Column(String(100), nullable=False)
    size = Column(Integer, nullable=False)
    uploaded_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    is_active = Column(Boolean, default=True)

    # ========================================================
    # NOUVEAU : rattachement à un dossier
    # ========================================================
    folder_id = Column(
        UUID(as_uuid=True),
        ForeignKey("folders.id", ondelete="SET NULL"),
        nullable=True
    )

    # ========================================================
    # NOUVEAU : relation ORM vers Folder
    # ========================================================
    folder = relationship("Folder", back_populates="documents")