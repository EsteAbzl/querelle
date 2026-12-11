import json
import logging
import uuid

import pytest
from fastapi import APIRouter, FastAPI
from fastapi.testclient import TestClient

from querelle_common.logs import RequestLogMiddleware, setup_logging


def make_client():
    # Fonction et non fixture : setup_logging doit voir le stdout capturé pendant le test.
    setup_logging("auth")
    # Le client de test journalise ses propres requêtes.
    logging.getLogger("httpx2").setLevel(logging.WARNING)
    app = FastAPI()
    app.add_middleware(RequestLogMiddleware)

    @app.get("/items/{item_id}")
    def item(item_id: str):
        logging.getLogger("app").info("dans la route")

    @app.get("/boom")
    def boom():
        raise RuntimeError("boom")

    router = APIRouter()

    @router.get("/users/{user_id}")
    def user(user_id: str):
        pass

    app.include_router(router, prefix="/api/auth")
    return TestClient(app, raise_server_exceptions=False)


def read_logs(capsys):
    return [json.loads(line) for line in capsys.readouterr().out.splitlines()]


def request_log(capsys):
    [log] = [log for log in read_logs(capsys) if log["message"] == "request"]
    return log


def test_request_log_has_expected_fields(capsys):
    client = make_client()
    client.get("/items/42")

    log = request_log(capsys)
    assert log["level"] == "INFO"
    assert log["service"] == "auth"
    assert log["method"] == "GET"
    assert log["route"] == "/items/{item_id}"
    assert log["status"] == 200
    assert log["duration_ms"] >= 0


def test_route_of_an_included_router_keeps_its_prefix(capsys):
    client = make_client()
    client.get("/api/auth/users/42")

    assert request_log(capsys)["route"] == "/api/auth/users/{user_id}"


def test_request_id_is_created_when_missing(capsys):
    client = make_client()
    request_id = client.get("/items/1").headers["x-request-id"]

    assert uuid.UUID(request_id)


def test_request_id_is_propagated_to_response_and_logs(capsys):
    client = make_client()
    response = client.get("/items/1", headers={"X-Request-ID": "abc-123"})

    assert response.headers["x-request-id"] == "abc-123"
    logs = {log["message"]: log for log in read_logs(capsys)}
    assert logs["request"]["request_id"] == "abc-123"
    assert logs["dans la route"]["request_id"] == "abc-123"


@pytest.mark.parametrize("bad_id", ["a" * 65, "a b", "<script>"])
def test_invalid_request_id_is_replaced(bad_id):
    client = make_client()
    response = client.get("/items/1", headers={"X-Request-ID": bad_id})

    assert uuid.UUID(response.headers["x-request-id"])


def test_query_string_is_never_logged(capsys):
    client = make_client()
    client.get("/inconnu?code=secret")

    out = capsys.readouterr().out
    assert "/inconnu" in out
    assert "secret" not in out


def test_unhandled_exception_is_logged_as_500(capsys):
    client = make_client()
    assert client.get("/boom").status_code == 500

    assert request_log(capsys)["status"] == 500


def test_exception_log_contains_traceback(capsys):
    setup_logging("auth")
    try:
        raise ValueError("oups")
    except ValueError:
        logging.getLogger("app").exception("échec")

    [log] = read_logs(capsys)
    assert log["message"] == "échec"
    assert "ValueError: oups" in log["exception"]


def test_uvicorn_logs_are_json_without_access_log(capsys):
    # uvicorn installe ses propres handlers avant de charger l'application.
    logging.getLogger("uvicorn").addHandler(logging.StreamHandler())
    logging.getLogger("uvicorn").propagate = False
    setup_logging("auth")

    logging.getLogger("uvicorn.error").info("démarré")
    logging.getLogger("uvicorn.access").info("GET /callback?code=secret")

    assert [log["message"] for log in read_logs(capsys)] == ["démarré"]
