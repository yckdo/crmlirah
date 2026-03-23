from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware
import os
import logging
from contextlib import asynccontextmanager

from app.core.config import settings
from app.core.database import init_db, async_session_maker
from app.core.security import hash_password
from app.models import AdminUser, Document, Authorization, AccessToken, AccessLog

# ============================================================
# Import routers
# ============================================================
from app.api.admin.auth import router as auth_router
from app.api.admin.documents import router as documents_router
from app.api.admin.authorizations import router as authorizations_router
from app.api.admin.tokens import router as tokens_router
from app.api.admin.logs import router as logs_router
from app.api.admin.stats import router as stats_router
from app.api.public.documents import router as public_router
from app.api.admin.folder import router as folder_router

# ============================================================
# Configure logging
# ============================================================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # ========================================================
    # Startup
    # ========================================================
    logger.info("Initialisation de la base de données...")
    await init_db()

    # ========================================================
    # Bootstrap admins
    # Objectif :
    # - créer manuellement jusqu'à 2 admins depuis le .env
    # - une seule fois
    # - puis désactiver BOOTSTRAP_ADMINS=false
    # ========================================================
    bootstrap_admins = os.getenv("BOOTSTRAP_ADMINS", "false").lower() == "true"

    # --------------------------------------------------------
    # Lecture des 2 comptes admin potentiels depuis le .env
    # --------------------------------------------------------
    admin_credentials = [
        {
            "username": os.getenv("ADMIN_1_USERNAME"),
            "password": os.getenv("ADMIN_1_PASSWORD"),
        },
        {
            "username": os.getenv("ADMIN_2_USERNAME"),
            "password": os.getenv("ADMIN_2_PASSWORD"),
        },
    ]

    async with async_session_maker() as session:
        from sqlalchemy import select, func

        # ----------------------------------------------------
        # Compter les admins déjà existants
        # ----------------------------------------------------
        count_result = await session.execute(
            select(func.count(AdminUser.id))
        )
        current_admin_count = count_result.scalar() or 0

        # ----------------------------------------------------
        # Créer les admins uniquement si le bootstrap est activé
        # ----------------------------------------------------
        if bootstrap_admins:
            logger.info("BOOTSTRAP_ADMINS=true détecté")

            for admin_data in admin_credentials:
                username = admin_data.get("username")
                password = admin_data.get("password")

                # ------------------------------------------------
                # Ignore les entrées incomplètes
                # ------------------------------------------------
                if not username or not password:
                    continue

                # ------------------------------------------------
                # Ne jamais dépasser 2 administrateurs
                # ------------------------------------------------
                if current_admin_count >= 2:
                    logger.warning("Maximum de 2 administrateurs atteint")
                    break

                # ------------------------------------------------
                # Vérifier si le compte existe déjà
                # ------------------------------------------------
                result = await session.execute(
                    select(AdminUser).where(AdminUser.username == username)
                )
                existing_admin = result.scalar_one_or_none()

                if existing_admin:
                    logger.info(f"Administrateur déjà existant : {username}")
                    continue

                # ------------------------------------------------
                # Création du compte admin
                # - mot de passe hashé
                # - aucun mot de passe loggué
                # ------------------------------------------------
                new_admin = AdminUser(
                    username=username,
                    password_hash=hash_password(password)
                )

                session.add(new_admin)
                await session.commit()

                current_admin_count += 1
                logger.info(f"Administrateur créé : {username}")

        else:
            logger.info("BOOTSTRAP_ADMINS=false : aucune création automatique d'admin")

    yield

    # ========================================================
    # Shutdown
    # ========================================================
    logger.info("Arrêt de l'application...")


app = FastAPI(
    title="GED LIRA Corp",
    description="Système de Gestion Électronique de Documents Sécurisé",
    version="1.0.0",
    lifespan=lifespan
)

# ============================================================
# CORS middleware
# IMPORTANT :
# - éviter CORS_ORIGINS=*
# - préférer le domaine prod exact
# ============================================================
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=settings.CORS_ORIGINS.split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================================================
# Include routers
# ============================================================
app.include_router(auth_router, prefix="/api/v1")
app.include_router(documents_router, prefix="/api/v1")
app.include_router(authorizations_router, prefix="/api/v1")
app.include_router(tokens_router, prefix="/api/v1")
app.include_router(logs_router, prefix="/api/v1")
app.include_router(stats_router, prefix="/api/v1")
app.include_router(public_router, prefix="/api")
app.include_router(folder_router, prefix="/api/v1")


@app.get("/api")
async def root():
    return {"message": "GED LIRA Corp API", "version": "1.0.0"}


@app.get("/api/health")
async def health():
    return {"status": "healthy"}