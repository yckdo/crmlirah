import os
from pathlib import Path
from dotenv import load_dotenv

# ============================================================
# GED LIRAH — Settings
# ============================================================
# Règles :
# - Toute la logique métier/calculs = backend
# - Le front ne contient aucune formule sensible
# - Upload limité et contrôlé
# ============================================================

ROOT_DIR = Path(__file__).parent.parent.parent
load_dotenv(ROOT_DIR / ".env")


class Settings:
    """Configuration centrale de l'application."""

    # -------------------------
    # Database
    # -------------------------
    DATABASE_URL: str = os.environ.get("DATABASE_URL", "")

    # -------------------------
    # JWT Admin
    # -------------------------
    JWT_SECRET: str = os.environ.get("JWT_SECRET", "")
    JWT_EXPIRES_SECONDS: int = int(os.environ.get("JWT_EXPIRES_SECONDS", 3600))

    # -------------------------
    # Private storage
    # -------------------------
    PRIVATE_DOCS_PATH: str = os.environ.get("PRIVATE_DOCS_PATH", "/app/data/private_docs")

    # -------------------------
    # CORS
    # -------------------------
    CORS_ORIGINS: str = os.environ.get("CORS_ORIGINS", "*")

    # -------------------------
    # Upload limits
    # -------------------------
    MAX_FILE_SIZE: int = 50 * 1024 * 1024  # 50MB

    # -------------------------
    # Allowed types
    # -------------------------
    # IMPORTANT :
    # - HTML autorisé (mais stocké en dossier + preview)
    ALLOWED_MIME_TYPES: list = [
        "application/pdf",
        "text/plain",
        "text/html",
        # images
        "image/png",
        "image/jpeg",
        "image/jpg",
        "image/gif",
        # word/excel (si tu les utilises encore)
        "application/msword",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/vnd.ms-excel",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ]


settings = Settings()