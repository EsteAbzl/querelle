import logging

import httpx2
from authlib.common.errors import AuthlibBaseError
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from joserfc.errors import JoseError
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app import google
from app.config import settings
from app.cookies import set_refresh_cookie
from app.db import Db
from app.models import User
from app.sessions import create_session

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get("/google/login")
async def google_login(request: Request):
    """Envoie le navigateur chez Google, qui le renverra sur /google/callback."""
    if not google.is_configured():
        raise HTTPException(503, "Connexion Google non configurée")
    callback_url = f"{settings.public_base_url}/api/auth/google/callback"
    return await google.google().authorize_redirect(request, callback_url)


@router.get("/google/callback")
async def google_callback(request: Request, db: Db):
    """Retour de Google : vérifie la réponse, trouve ou crée le compte, ouvre la session."""
    if not google.is_configured():
        raise HTTPException(503, "Connexion Google non configurée")
    try:
        # Authlib vérifie state, échange le code, puis vérifie l'id_token :
        # signature de Google, iss, aud, exp et nonce.
        token = await google.google().authorize_access_token(request)
        google_sub = token["userinfo"]["sub"]
    except (AuthlibBaseError, JoseError, httpx2.HTTPError, KeyError) as error:
        # Refus de l'utilisateur, state invalide, Google injoignable ou réponse invalide.
        logger.warning("google_login_failed", extra={"fields": {"error": repr(error)}})
        # Une page du front, jamais du JSON brut dans le navigateur.
        return RedirectResponse("/login?error=google", status_code=302)

    # ON CONFLICT : deux connexions simultanées du même compte n'en créent qu'un.
    await db.execute(
        insert(User).values(google_sub=google_sub).on_conflict_do_nothing(index_elements=["google_sub"])
    )
    user = await db.scalar(select(User).where(User.google_sub == google_sub))
    raw_token = await create_session(db, user)

    # Chemin relatif : le front est servi par la même adresse (Traefik).
    response = RedirectResponse("/" if user.username else "/onboarding/username", status_code=302)
    set_refresh_cookie(response, raw_token)
    return response
