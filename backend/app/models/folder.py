from sqlalchemy import Column, String, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
import uuid

from ..core.database import Base

# ============================================================
# GED LIRAH — Folder Model
# ============================================================
# Objectif :
# - représenter un dossier
# - permettre une arborescence avec parent_id
# - rattacher des documents à un dossier
#
# Structure possible :
# - Dossier racine : parent_id = NULL
# - Sous-dossier   : parent_id = id d'un autre dossier
# ============================================================

class Folder(Base):
    __tablename__ = "folders"

    # --------------------------------------------------------
    # Identifiant unique du dossier
    # UUID PostgreSQL pour rester cohérent avec Document.id
    # --------------------------------------------------------
    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    # --------------------------------------------------------
    # Nom du dossier
    # Exemple :
    # - "Comptabilité"
    # - "Contrats"
    # - "Patients"
    # --------------------------------------------------------
    name = Column(
        String(255),
        nullable=False
    )

    # --------------------------------------------------------
    # Parent du dossier
    # - NULL => dossier racine
    # - UUID => sous-dossier d'un autre dossier
    #
    # ondelete="CASCADE" :
    # si un dossier parent est supprimé,
    # ses sous-dossiers peuvent être supprimés aussi
    # --------------------------------------------------------
    parent_id = Column(
        UUID(as_uuid=True),
        ForeignKey("folders.id", ondelete="CASCADE"),
        nullable=True
    )

    # --------------------------------------------------------
    # Date de création du dossier
    # --------------------------------------------------------
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    # ========================================================
    # RELATION : parent
    # ========================================================
    # Permet d'accéder au dossier parent depuis un dossier enfant
    # Exemple :
    #   folder.parent
    # ========================================================
    parent = relationship(
        "Folder",
        remote_side=[id],
        back_populates="children"
    )

    # ========================================================
    # RELATION : enfants
    # ========================================================
    # Permet d'accéder aux sous-dossiers
    # Exemple :
    #   folder.children
    # ========================================================
    children = relationship(
        "Folder",
        back_populates="parent",
        cascade="all, delete"
    )

    # ========================================================
    # RELATION : documents contenus dans ce dossier
    # ========================================================
    # Correspond à :
    #   Document.folder = relationship("Folder", back_populates="documents")
    # ========================================================
    documents = relationship(
        "Document",
        back_populates="folder"
    )