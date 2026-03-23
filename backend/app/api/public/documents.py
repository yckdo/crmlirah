# ============================================================
# GED LIRAH — Public Document Router
# ============================================================
# Endpoints :
# - GET /d/{token}/view            -> stream / FileResponse (consomme 1 usage)
# - GET /d/{token}/styles.css      -> asset HTML dossier (NE consomme PAS)
# - GET /d/{token}/app.js          -> asset HTML dossier (NE consomme PAS)
# - GET /d/{token}/assets/{path}   -> autres assets (NE consomme PAS) (optionnel mais recommandé)
# - GET /d/{token}/info            -> infos token/doc (NE consomme PAS)
# - GET /d/{token}                 -> compat, redirige vers /view
#
# Notes :
# - HTML est stocké en dossier : <slug>/index.html + styles.css + app.js (+ images...)
# - /view renvoie index.html brut (pas de wrapper) pour ne pas casser le DOM et les assets
# - Les assets doivent NE PAS consommer un usage, sinon 1 css + 1 js = 2 usages perdus
# - IMPORTANT FIX :
#   Quand /view consomme 1 usage (max_usage=1), les assets doivent pouvoir se charger
#   même si usage_count == max_usage, sinon ils retournent 410 et la page casse.
#   => On n'applique la règle max_usage QUE si consume_usage=True
# ============================================================

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.responses import StreamingResponse, FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from datetime import datetime, timezone
import os
import aiofiles
import mimetypes

from ...core.database import get_db
from ...core.config import settings
from ...models.access_token import AccessToken
from ...models.authorization import Authorization
from ...models.document import Document
from ...models.access_log import AccessLog, AccessStatus

router = APIRouter(tags=["Public"])


# ============================================================
# Logging
# ============================================================

async def log_access(
    db: AsyncSession,
    token_id: str | None,
    ip_address: str | None,
    user_agent: str,
    status_value: AccessStatus,
) -> None:
    """
    Ajoute une ligne de log d'accès.

    - token_id peut être None si le token est invalide/inexistant.
    - user_agent est tronqué côté appelant.
    """
    log = AccessLog(
        token_id=token_id,
        ip_address=ip_address,
        user_agent=user_agent,
        status=status_value,
    )
    db.add(log)
    await db.commit()


# ============================================================
# Token validation
# ============================================================

async def validate_token_access(
    token: str,
    request: Request,
    db: AsyncSession,
    consume_usage: bool = True,
):
    """
    Valide le token et retourne (access_token, doc, file_path).

    Paramètres :
    - consume_usage=True  : incrémente usage_count et log SUCCESS
    - consume_usage=False : ne touche pas aux compteurs (utile pour assets)

    IMPORTANT :
    - La limite max_usage DOIT être appliquée uniquement quand consume_usage=True,
      sinon les assets (css/js/images) cassent la page après le premier /view.
    """
    now = datetime.now(timezone.utc)
    ip_address = request.client.host if request.client else None
    user_agent = (request.headers.get("user-agent", "") or "")[:500]

    # 1) Charger token + doc
    result = await db.execute(
        select(AccessToken, Document)
        .join(Document, AccessToken.document_id == Document.id)
        .where(AccessToken.token == token)
    )
    row = result.first()

    if not row:
        # Token inconnu => log INVALID
        await log_access(db, None, ip_address, user_agent, AccessStatus.INVALID)
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lien invalide ou inexistant",
        )

    access_token, doc = row

    # 2) Expiration (toujours bloquant)
    if access_token.expires_at < now:
        await log_access(db, str(access_token.id), ip_address, user_agent, AccessStatus.EXPIRED)
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="Ce lien a expiré",
        )

    # 3) Doc actif (toujours bloquant)
    if not doc.is_active:
        await log_access(db, str(access_token.id), ip_address, user_agent, AccessStatus.INVALID)
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ce document n'est plus disponible",
        )

    # 4) Chemin fichier (toujours bloquant)
    file_path = os.path.join(settings.PRIVATE_DOCS_PATH, doc.filename)
    if not os.path.exists(file_path):
        await log_access(db, str(access_token.id), ip_address, user_agent, AccessStatus.INVALID)
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Fichier non trouvé sur le serveur",
        )

    # 5) Limite d'usage (bloquant UNIQUEMENT si on consomme)
    if consume_usage and access_token.usage_count >= access_token.max_usage:
        await log_access(db, str(access_token.id), ip_address, user_agent, AccessStatus.MAXED)
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="Ce lien a atteint son nombre maximum d'utilisations",
        )

    # 6) Consommer usage si demandé (uniquement sur /view)
    if consume_usage:
        access_token.usage_count += 1

        # Marquer "used" si on atteint la limite
        if access_token.usage_count >= access_token.max_usage:
            access_token.used = True

        await log_access(db, str(access_token.id), ip_address, user_agent, AccessStatus.SUCCESS)
        await db.commit()

    return access_token, doc, file_path


# ============================================================
# Helpers HTML dossier
# ============================================================

def _is_html_folder_document(doc: Document) -> bool:
    """
    Retourne True si doc = HTML stocké en dossier (<slug>/index.html).
    """
    return doc.mime_type == "text/html" and doc.filename.replace("\\", "/").endswith("/index.html")


def _safe_join_public_doc(base_dir: str, *parts: str) -> str:
    """
    Join sécurisé pour empêcher ../ (path traversal).
    """
    base = os.path.abspath(base_dir)
    candidate = os.path.abspath(os.path.join(base, *parts))

    if not (candidate == base or candidate.startswith(base + os.sep)):
        raise HTTPException(status_code=400, detail="Chemin invalide")

    return candidate


async def _serve_html_folder_asset(
    token: str,
    asset_rel_path: str,
    request: Request,
    db: AsyncSession,
):
    """
    Sert un asset d'un HTML dossier sans consommer d'usage.

    Exemples :
    - styles.css
    - app.js
    - img/logo.png
    """
    # IMPORTANT : consume_usage=False (ne pas incrémenter)
    # IMPORTANT FIX : ne pas bloquer les assets même si le token est maxed
    _, doc, _ = await validate_token_access(token, request, db, consume_usage=False)

    # Vérifier que le doc est bien un HTML dossier
    if not _is_html_folder_document(doc):
        raise HTTPException(status_code=400, detail="Assets non disponibles pour ce document")

    # dossier doc = PRIVATE_DOCS_PATH/<slug>/
    slug_dir = os.path.dirname(doc.filename).replace("\\", "/")
    base_abs_dir = os.path.join(settings.PRIVATE_DOCS_PATH, slug_dir)

    # Construire le chemin absolu de l'asset (join sécurisé)
    abs_asset = _safe_join_public_doc(base_abs_dir, asset_rel_path)

    if not os.path.exists(abs_asset):
        raise HTTPException(status_code=404, detail="Asset introuvable")

    # Déduire le mime type
    media_type, _ = mimetypes.guess_type(abs_asset)

    return FileResponse(
        path=abs_asset,
        media_type=media_type or "application/octet-stream",
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma": "no-cache",
            "X-Content-Type-Options": "nosniff",
        },
    )


# ============================================================
# Routes assets (IMPORTANT : placer avant /d/{token} "catch-all")
# ============================================================

@router.get("/d/{token}/styles.css")
async def view_html_styles_css(token: str, request: Request, db: AsyncSession = Depends(get_db)):
    """
    Route courte pour styles.css (index.html le référence en relatif).
    """
    return await _serve_html_folder_asset(token, "styles.css", request, db)


@router.get("/d/{token}/app.js")
async def view_html_app_js(token: str, request: Request, db: AsyncSession = Depends(get_db)):
    """
    Route courte pour app.js (index.html le référence en relatif).
    """
    return await _serve_html_folder_asset(token, "app.js", request, db)


@router.get("/d/{token}/assets/{asset_path:path}")
async def view_html_asset_generic(
    token: str,
    asset_path: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    Route générique pour images/fonts/etc : /d/<token>/assets/...
    """
    return await _serve_html_folder_asset(token, asset_path, request, db)


# ============================================================
# View (consomme usage)
# ============================================================

@router.get("/d/{token}/view")
async def view_document(token: str, request: Request, db: AsyncSession = Depends(get_db)):
    """
    Affiche le document en inline :
    - HTML dossier : FileResponse(index.html) brut (pas de wrapper)
    - autres fichiers : StreamingResponse
    """
    _, doc, file_path = await validate_token_access(token, request, db, consume_usage=True)

    # HTML dossier => servir index.html brut
    if doc.mime_type == "text/html" and _is_html_folder_document(doc):
        return FileResponse(
            path=file_path,
            media_type="text/html",
            headers={
                "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
                "Pragma": "no-cache",
                "X-Content-Type-Options": "nosniff",
            },
        )

    # HTML simple (fallback)
    if doc.mime_type == "text/html":
        return FileResponse(
            path=file_path,
            media_type="text/html",
            headers={
                "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
                "Pragma": "no-cache",
                "X-Content-Type-Options": "nosniff",
            },
        )

    # Autres fichiers => stream
    async def file_iterator():
        async with aiofiles.open(file_path, "rb") as f:
            while True:
                chunk = await f.read(8192)
                if not chunk:
                    break
                yield chunk

    return StreamingResponse(
        file_iterator(),
        media_type=doc.mime_type,
        headers={
            "Content-Disposition": "inline",
            "Content-Length": str(doc.size),
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma": "no-cache",
            "X-Content-Type-Options": "nosniff",
        },
    )


# ============================================================
# Info (ne consomme pas)
# ============================================================

@router.get("/d/{token}/info")
async def get_document_info(token: str, db: AsyncSession = Depends(get_db)):
    """
    Retourne les infos d'un token (sans consommer d'usage).
    """
    now = datetime.now(timezone.utc)

    result = await db.execute(
        select(AccessToken, Document, Authorization)
        .join(Document, AccessToken.document_id == Document.id)
        .join(Authorization, AccessToken.authorization_id == Authorization.id)
        .where(AccessToken.token == token)
    )
    row = result.first()

    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lien invalide")

    access_token, doc, auth = row

    is_expired = access_token.expires_at < now
    is_maxed = access_token.usage_count >= access_token.max_usage
    is_active = doc.is_active and not is_expired and not is_maxed

    previewable_types = [
        "application/pdf",
        "image/png", "image/jpeg", "image/jpg", "image/gif", "image/webp",
        "text/html", "text/plain",
    ]
    can_preview = doc.mime_type in previewable_types

    return {
        "document_name": doc.original_filename,
        "mime_type": doc.mime_type,
        "size": doc.size,
        "recipient": f"{auth.first_name} {auth.last_name}",
        "is_active": is_active,
        "is_expired": is_expired,
        "is_maxed": is_maxed,
        "usage_count": access_token.usage_count,
        "max_usage": access_token.max_usage,
        "expires_at": access_token.expires_at.isoformat(),
        "can_preview": can_preview,
    }


# ============================================================
# Compat (placer EN DERNIER)
# ============================================================

@router.get("/d/{token}")
async def access_document_redirect(token: str, request: Request, db: AsyncSession = Depends(get_db)):
    """
    Compat : /d/<token> redirige vers le comportement /view.
    """
    return await view_document(token, request, db)