from fastapi import FastAPI
from querelle_common.logs import RequestLogMiddleware, setup_logging

from app.routers import jwks

setup_logging("auth")

app = FastAPI(title="Querelle - auth")
app.add_middleware(RequestLogMiddleware)
app.include_router(jwks.router, prefix="/api/auth")


@app.get("/api/auth/health")
async def health():
    return {"status": "ok"}
