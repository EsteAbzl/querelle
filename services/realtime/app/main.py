import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from querelle_common.auth import AccessTokenVerifier
from querelle_common.logs import RequestLogMiddleware, setup_logging

from app.config import settings
from app.membership import MembershipClient
from app.routers import ws
from app.tokens import TokenChecker

setup_logging("realtime")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Demande à chat si un utilisateur est membre d'un serveur (ADR-0010).
    app.state.membership = MembershipClient(
        settings.chat_internal_url, timeout=settings.membership_timeout
    )
    try:
        yield
    finally:
        await app.state.membership.aclose()


def create_app() -> FastAPI:
    app = FastAPI(title="Querelle - realtime", lifespan=lifespan)
    app.add_middleware(RequestLogMiddleware)
    # Vérifie les tokens avec les clés publiques d'auth (mises en cache).
    app.state.token_checker = TokenChecker(AccessTokenVerifier(settings.auth_jwks_url))
    # Traefik route /ws vers realtime sans changer le chemin.
    app.include_router(ws.router)

    @app.get("/api/realtime/health")
    async def health():
        return {"status": "ok"}

    return app


app = create_app()
