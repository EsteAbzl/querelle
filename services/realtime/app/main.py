import logging

from fastapi import FastAPI
from querelle_common.logs import RequestLogMiddleware, setup_logging

setup_logging("realtime")
logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    app = FastAPI(title="Querelle - realtime")
    app.add_middleware(RequestLogMiddleware)

    @app.get("/api/realtime/health")
    async def health():
        return {"status": "ok"}

    return app


app = create_app()
