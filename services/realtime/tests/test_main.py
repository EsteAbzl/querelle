from fastapi.testclient import TestClient

from app.main import app


def test_health():
    response = TestClient(app).get("/api/realtime/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_responses_carry_a_request_id():
    response = TestClient(app).get(
        "/api/realtime/health", headers={"X-Request-ID": "abc"}
    )

    assert response.headers["x-request-id"] == "abc"
