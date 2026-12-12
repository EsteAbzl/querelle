import asyncio
from contextlib import asynccontextmanager

import fakeredis
import pytest
from fastapi import FastAPI, WebSocket
from fastapi.testclient import TestClient

from querelle_common.events import (
    Event,
    EventSubscriber,
    server_topic,
    subscriber_service,
)
from querelle_common.events.subscriber_service import Subscriber, subscriber_lifespan

TOPIC = server_topic("abc")


@pytest.fixture
def server():
    return fakeredis.FakeServer()


@pytest.fixture
def fake_redis(server, monkeypatch):
    # Le lifespan reçoit un client fakeredis au lieu d'un vrai Redis.
    client = fakeredis.FakeAsyncRedis(server=server, decode_responses=True)
    monkeypatch.setattr(
        subscriber_service, "create_subscriber_redis", lambda url: client
    )
    return client


def make_app(server, received):
    # Un mini service realtime : lifespan, une route HTTP et une route WebSocket.
    async def handler(topic, event):
        received.append((topic, event))

    async def on_connection_lost():
        pass

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        async with subscriber_lifespan(
            app, "redis://inutile", handler, on_connection_lost
        ):
            yield

    app = FastAPI(lifespan=lifespan)

    @app.post("/check")
    async def check(subscriber: Subscriber):
        # subscribe confirmé, puis publication par un autre client (comme chat).
        await subscriber.subscribe(TOPIC)
        publisher = fakeredis.FakeAsyncRedis(server=server, decode_responses=True)
        await publisher.publish(TOPIC, Event(type="message.created").to_json())
        await publisher.aclose()
        async with asyncio.timeout(2):
            while not received:
                await asyncio.sleep(0.01)
        return {"topics": sorted(subscriber.topics)}

    @app.websocket("/ws")
    async def ws(websocket: WebSocket, subscriber: Subscriber):
        await websocket.accept()
        await subscriber.subscribe(TOPIC)
        await websocket.send_json({"topics": sorted(subscriber.topics)})
        await websocket.close()

    return app


def test_la_boucle_tourne_et_relaie_les_evenements(server, fake_redis):
    received = []
    with TestClient(make_app(server, received)) as client:
        assert client.post("/check").json() == {"topics": [TOPIC]}
    assert [(t, e.type) for t, e in received] == [(TOPIC, "message.created")]


def test_la_dependance_marche_dans_une_route_websocket(server, fake_redis):
    with TestClient(make_app(server, [])) as client:
        with client.websocket_connect("/ws") as websocket:
            assert websocket.receive_json() == {"topics": [TOPIC]}


def test_l_arret_annule_la_boucle_et_ferme_la_connexion(
    server, fake_redis, monkeypatch
):
    closed = []
    original = fake_redis.aclose

    async def aclose(*args, **kwargs):
        closed.append(True)
        await original(*args, **kwargs)

    monkeypatch.setattr(fake_redis, "aclose", aclose)
    app = make_app(server, [])
    with TestClient(app):
        assert isinstance(app.state.event_subscriber, EventSubscriber)
    assert closed == [True]


def test_un_plantage_de_la_boucle_est_journalise(
    server, fake_redis, monkeypatch, caplog
):
    async def crash(self, handler, on_connection_lost):
        raise RuntimeError("bug")

    monkeypatch.setattr(EventSubscriber, "run", crash)
    with caplog.at_level("ERROR"), TestClient(make_app(server, [])):
        pass  # l'arrêt ne doit pas planter non plus
    assert any(r.message == "redis_subscriber_crashed" for r in caplog.records)
