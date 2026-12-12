from fastapi.testclient import TestClient
from querelle_common.events import EventPublisher

from app.main import app


def test_health():
    response = TestClient(app).get("/api/chat/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_responses_carry_a_request_id():
    response = TestClient(app).get(
        "/api/chat/health", headers={"X-Request-ID": "abc"}
    )

    assert response.headers["x-request-id"] == "abc"


def test_the_publisher_is_ready_at_startup():
    # Aucune connexion à Redis au démarrage : chat démarre même sans Redis.
    with TestClient(app):
        assert isinstance(app.state.event_publisher, EventPublisher)
