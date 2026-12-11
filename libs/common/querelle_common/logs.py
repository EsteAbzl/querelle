import json
import logging
import re
import sys
import time
import uuid
from contextvars import ContextVar
from datetime import UTC, datetime

from starlette.datastructures import Headers, MutableHeaders

REQUEST_ID_HEADER = "X-Request-ID"
VALID_REQUEST_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")

request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)
request_logger = logging.getLogger("querelle.request")


class JsonFormatter(logging.Formatter):
    def __init__(self, service: str):
        super().__init__()
        self.service = service

    def format(self, record: logging.LogRecord) -> str:
        log = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "service": self.service,
            "logger": record.name,
            "request_id": request_id_var.get(),
            "message": record.getMessage(),
            # Champs propres à un log : logger.info("...", extra={"fields": {...}})
            **getattr(record, "fields", {}),
        }
        if record.exc_info:
            log["exception"] = self.formatException(record.exc_info)
        return json.dumps(log, ensure_ascii=False, default=str)


def setup_logging(service: str) -> None:
    """Journalise tout en JSON sur stdout. À appeler au chargement de l'application."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter(service))
    logging.basicConfig(level=logging.INFO, handlers=[handler], force=True)

    uvicorn = logging.getLogger("uvicorn")
    uvicorn.handlers.clear()
    uvicorn.propagate = True
    # Remplacé par RequestLogMiddleware ; il écrirait aussi la query string (code OAuth).
    logging.getLogger("uvicorn.access").disabled = True


def route_template(scope) -> str:
    """Route avec ses paramètres (/users/{user_id}) : regroupe les logs d'une même route."""
    route, path = scope.get("route"), scope["path"]
    if route is None:  # aucune route trouvée (404)
        return path
    # FastAPI ne garde pas le préfixe d'include_router dans route.path : on le retrouve
    # comme la partie de l'URL qui précède ce que la route reconnaît.
    for index, character in enumerate(path):
        if character == "/" and route.path_regex.match(path[index:]):
            return path[:index] + route.path
    return route.path


class RequestLogMiddleware:
    """Attribue un request_id à chaque requête HTTP et la journalise."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = Headers(scope=scope).get(REQUEST_ID_HEADER, "")
        if not VALID_REQUEST_ID.fullmatch(request_id):
            request_id = str(uuid.uuid4())
        request_id_var.set(request_id)

        status = 500  # si l'application plante avant d'avoir répondu
        start = time.perf_counter()

        async def send_with_request_id(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)[REQUEST_ID_HEADER] = request_id
            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        finally:
            request_logger.info(
                "request",
                extra={
                    "fields": {
                        "method": scope["method"],
                        "route": route_template(scope),
                        "status": status,
                        "duration_ms": round((time.perf_counter() - start) * 1000, 1),
                    }
                },
            )
