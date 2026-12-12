from contextlib import asynccontextmanager

import fakeredis
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from querelle_common.events import Event, EventPublisher, server_topic
from querelle_common.events.service import (
    Publisher,
    get_publisher,
    publisher_lifespan,
    redis_ping,
)
from querelle_common.events.testing import RecordingPublisher

# Port fermé : aucun Redis ne répond.
UNREACHABLE_REDIS = "redis://127.0.0.1:1/0"


def make_app(redis_url: str) -> FastAPI:
    # Un mini service chat : lifespan, une route qui publie, et /health.
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        async with publisher_lifespan(app, redis_url):
            yield

    app = FastAPI(lifespan=lifespan)

    @app.post("/servers/{server_id}/messages")
    async def create_message(server_id: str, publisher: Publisher):
        event = Event(type="message.created", data={"server_id": server_id})
        published = await publisher.publish(server_topic(server_id), event)
        return {"published": published}

    @app.get("/health")
    async def health():
        redis_ok = await redis_ping(app.state.redis)
        return {"status": "ok", "redis": "ok" if redis_ok else "down"}

    return app


def test_le_service_demarre_meme_sans_redis():
    # La publication est « au mieux » : chat doit démarrer et répondre sans Redis.
    with TestClient(make_app(UNREACHABLE_REDIS)) as client:
        assert isinstance(client.app.state.event_publisher, EventPublisher)
        assert client.get("/health").json() == {"status": "ok", "redis": "down"}
        response = client.post("/servers/abc/messages")
        assert response.status_code == 200
        assert response.json() == {"published": False}


def test_la_route_recoit_le_publisher_et_publie():
    recorder = RecordingPublisher()
    app = make_app(UNREACHABLE_REDIS)
    app.dependency_overrides[get_publisher] = lambda: recorder

    with TestClient(app) as client:
        assert client.post("/servers/abc/messages").json() == {"published": True}

    assert recorder.types() == ["message.created"]
    topic, event = recorder.published[0]
    assert topic == "server:abc"
    assert event.data == {"server_id": "abc"}


def test_le_client_redis_est_ferme_a_l_arret(monkeypatch):
    closed = []
    app = make_app(UNREACHABLE_REDIS)
    with TestClient(app):
        redis = app.state.redis
        original = redis.aclose

        async def aclose(*args, **kwargs):
            closed.append(True)
            await original(*args, **kwargs)

        monkeypatch.setattr(redis, "aclose", aclose)
    assert closed == [True]


async def test_recording_publisher_simule_une_panne():
    recorder = RecordingPublisher(fail=True)
    assert await recorder.publish("server:abc", Event(type="a")) is False
    assert recorder.published == []


@pytest.fixture
def server():
    return fakeredis.FakeServer()


async def test_redis_ping(server):
    redis = fakeredis.FakeAsyncRedis(server=server)
    assert await redis_ping(redis) is True

    server.connected = False
    assert await redis_ping(redis) is False
    await redis.aclose()
