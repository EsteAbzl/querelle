import logging

from fastapi import FastAPI
from querelle_common.logs import RequestLogMiddleware, setup_logging
from starlette.middleware.sessions import SessionMiddleware

from app import google as google_oauth
from app.config import settings
from app.keys import OwnKeyVerifier
from app.routers import demo, google, jwks, me, session

setup_logging("auth")
logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    app = FastAPI(title="Querelle - auth")
    # Cookie signé, seulement pendant la connexion Google. Lax et non Strict : le retour
    # de Google est une navigation depuis un autre site, un cookie Strict n'y serait pas envoyé.
    app.add_middleware(
        SessionMiddleware,
        secret_key=google_oauth.SESSION_SECRET,
        session_cookie="google_login",
        max_age=600,
        path="/api/auth/google",
        same_site="lax",
        https_only=True,
    )
    app.add_middleware(RequestLogMiddleware)
    app.state.token_verifier = OwnKeyVerifier()  # utilisé par CurrentUser
    app.include_router(jwks.router, prefix="/api/auth")
    app.include_router(session.router, prefix="/api/auth")
    app.include_router(me.router, prefix="/api/auth")
    app.include_router(google.router, prefix="/api/auth")
    if settings.auth_demo_login:
        # Désactivée, la route n'existe pas du tout (404).
        app.include_router(demo.router, prefix="/api/auth")
        logger.warning("AUTH_DEMO_LOGIN=true : n'importe qui peut créer un compte sans Google")

    @app.get("/api/auth/health")
    async def health():
        return {"status": "ok"}

    return app


app = create_app()
