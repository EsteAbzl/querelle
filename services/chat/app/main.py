import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from querelle_common.auth import AccessTokenVerifier
from querelle_common.events.service import publisher_lifespan
from querelle_common.logs import RequestLogMiddleware, setup_logging

from app.config import settings
from app.routers import channels, internal, invites, messages, servers

setup_logging("chat")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Publie les événements sur server:{id} après chaque écriture (ADR-0006).
    async with publisher_lifespan(app, settings.redis_url):
        yield


def create_app() -> FastAPI:
    app = FastAPI(title="Querelle - chat", lifespan=lifespan)
    app.add_middleware(RequestLogMiddleware)
    # Vérifie les tokens avec les clés publiques d'auth (utilisé par CurrentUser).
    app.state.token_verifier = AccessTokenVerifier(settings.auth_jwks_url)

    app.include_router(internal.router)
    app.include_router(servers.router, prefix="/api")
    app.include_router(invites.router, prefix="/api")
    app.include_router(channels.router, prefix="/api")
    app.include_router(messages.router, prefix="/api")

    @app.get("/api/chat/health")
    async def health():
        return {"status": "ok"}

    return app


app = create_app()
