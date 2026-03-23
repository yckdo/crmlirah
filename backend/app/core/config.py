import os
from pathlib import Path
from dotenv import load_dotenv

# ============================================================
# CRM LIRAH — Settings
# ============================================================

ROOT_DIR = Path(__file__).parent.parent.parent
load_dotenv(ROOT_DIR / ".env")


class Settings:
    """Configuration centrale de l'application."""

    # Database PostgreSQL
    DATABASE_URL: str = os.environ.get("DATABASE_URL", "")

    # JWT Admin
    JWT_SECRET: str = os.environ.get("JWT_SECRET", "")
    JWT_EXPIRES_SECONDS: int = int(os.environ.get("JWT_EXPIRES_SECONDS", 86400))

    # Private storage
    PRIVATE_DOCS_PATH: str = os.environ.get("PRIVATE_DOCS_PATH", "/app/data/private_docs")

    # CORS
    CORS_ORIGINS: str = os.environ.get("CORS_ORIGINS", "*")

    # Upload limits
    MAX_FILE_SIZE: int = 50 * 1024 * 1024  # 50MB

    # Allowed MIME types
    ALLOWED_MIME_TYPES: list = [
        "application/pdf",
        "text/plain",
        "text/html",
        "image/png",
        "image/jpeg",
        "image/jpg",
        "image/gif",
        "application/msword",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/vnd.ms-excel",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ]


settings = Settings()
