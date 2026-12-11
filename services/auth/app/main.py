from fastapi import FastAPI
from querelle_common.logs import RequestLogMiddleware, setup_logging

setup_logging("auth")

app = FastAPI(title="Querelle - auth")
app.add_middleware(RequestLogMiddleware)


@app.get("/api/auth/health")
async def health():
    return {"status": "ok"}
