from sqlalchemy import Column, String, Boolean, DateTime, Integer, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from datetime import datetime, timezone
import uuid
from ..core.database import Base


class AccessToken(Base):
    """
    Représente un lien sécurisé d'accès à un document.

    Deux types possibles :
    - Token utilisateur (lié à une Authorization)
    - Token preview admin (authorization_id = NULL)
    """

    __tablename__ = 'access_tokens'

    # Identifiant unique du token
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # ⚠️ IMPORTANT : nullable=True pour permettre les preview admin
    authorization_id = Column(
        UUID(as_uuid=True),
        ForeignKey('authorizations.id'),
        nullable=True  # ✅ CORRECTION ICI
    )

    # Document associé (obligatoire)
    document_id = Column(
        UUID(as_uuid=True),
        ForeignKey('documents.id'),
        nullable=False
    )

    # Valeur du token (string unique)
    token = Column(String(255), unique=True, nullable=False)

    # Date d'expiration
    expires_at = Column(DateTime(timezone=True), nullable=False)

    # Indique si le token est marqué comme utilisé
    used = Column(Boolean, default=False)

    # Nombre maximum d'utilisations autorisées
    max_usage = Column(Integer, default=10000)

    # Nombre actuel d'utilisations
    usage_count = Column(Integer, default=0)

    # Date de création
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc)
    )