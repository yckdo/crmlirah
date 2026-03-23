"""
CRM LIRAH - API Gateway
Architecture Microservices
"""
from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware
import os
import logging
from contextlib import asynccontextmanager

from app.core.config import settings
from app.core.database import init_db, async_session_maker
from app.core.security import hash_password
from app.models import User, UserRole

# Import des services (microservices)
from app.services.auth.routes import router as auth_router
from app.services.documents.routes import router as documents_router
from app.services.authorizations.routes import router as authorizations_router
from app.api.public import router as public_router
from app.api.stats import router as stats_router

# ============================================================
# Configuration logging
# ============================================================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle de l'application"""
    logger.info("Initialisation de la base de données...")
    await init_db()

    # Bootstrap admin initial
    bootstrap_admins = os.getenv("BOOTSTRAP_ADMINS", "false").lower() == "true"
    
    if bootstrap_admins:
        async with async_session_maker() as session:
            from sqlalchemy import select
            
            # Vérifier si admin existe
            result = await session.execute(
                select(User).where(User.username == os.getenv("ADMIN_1_USERNAME", "admin"))
            )
            existing = result.scalar_one_or_none()
            
            if not existing:
                admin = User(
                    username=os.getenv("ADMIN_1_USERNAME", "admin"),
                    password_hash=hash_password(os.getenv("ADMIN_1_PASSWORD", "admin123")),
                    role=UserRole.ADMIN,
                    first_name="Admin",
                    last_name="CRM LIRAH"
                )
                session.add(admin)
                await session.commit()
                logger.info(f"Admin créé: {admin.username}")
            else:
                logger.info("Admin existant, skip bootstrap")

    logger.info("CRM LIRAH démarré avec succès!")
    yield
    logger.info("Arrêt de CRM LIRAH...")


app = FastAPI(
    title="CRM LIRAH",
    description="CRM et Gestion Documentaire - Architecture Microservices",
    version="2.0.0",
    lifespan=lifespan
)

# ============================================================
# CORS middleware
# ============================================================
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=settings.CORS_ORIGINS.split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================================================
# Enregistrement des microservices (API Gateway pattern)
# ============================================================
# Service Auth
app.include_router(auth_router, prefix="/api/v1")

# Service Documents
app.include_router(documents_router, prefix="/api/v1")

# Service Autorisations
app.include_router(authorizations_router, prefix="/api/v1")

# Service Stats
app.include_router(stats_router, prefix="/api/v1")

# Routes publiques
app.include_router(public_router, prefix="/api")


# ============================================================
# Routes de base
# ============================================================
@app.get("/api")
async def root():
    return {
        "name": "CRM LIRAH",
        "version": "2.0.0",
        "services": ["auth", "documents", "authorizations", "stats"]
    }


@app.get("/api/health")
async def health():
    return {"status": "healthy", "service": "crm-lirah"}
