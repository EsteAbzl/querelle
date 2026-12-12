import fakeredis
import pytest
from fastapi.testclient import TestClient
from querelle_common.events import Event, server_topic, subscriber_service
from support import FakeChecker, FakeMembership

from app.config import settings
from app.main import create_app


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def redis_server():
    """Un faux Redis en mémoire ; redis_server.connected = False le « coupe »."""
    return fakeredis.FakeServer()


@pytest.fixture
def app(monkeypatch, redis_server):
    monkeypatch.setattr(settings, "auth_timeout", 0.3)
    monkeypatch.setattr(
        subscriber_service,
        "create_subscriber_redis",
        lambda url: fakeredis.FakeAsyncRedis(
            server=redis_server, decode_responses=True
        ),
    )
    app = create_app()
    app.state.token_checker = FakeChecker()
    app.state.membership = FakeMembership()
    return app


@pytest.fixture
def client(app):
    with TestClient(app) as client:
        yield client


@pytest.fixture
def publish(client, redis_server):
    """Publie un événement sur le faux Redis, comme le ferait chat."""

    async def _publish(server_id, event):
        redis = fakeredis.FakeAsyncRedis(server=redis_server, decode_responses=True)
        await redis.publish(server_topic(server_id), event.to_json())
        await redis.aclose()

    def publish(server_id, type="message.created", **data):
        event = Event(type=type, data={"server_id": str(server_id), **data})
        client.portal.call(_publish, server_id, event)

    return publish
