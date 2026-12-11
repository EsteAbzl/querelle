import json
import time

import fakeredis
import pytest

from querelle_common.events import Event, EventPublisher, create_redis, server_topic
from querelle_common.logs import JsonFormatter


@pytest.fixture
def server():
    return fakeredis.FakeServer()


@pytest.fixture
async def redis(server):
    client = fakeredis.FakeAsyncRedis(server=server, decode_responses=True)
    yield client
    await client.aclose()


async def test_un_abonne_recoit_l_enveloppe(redis):
    topic = server_topic("abc")
    pubsub = redis.pubsub()
    await pubsub.subscribe(topic)
    await pubsub.get_message(timeout=1)  # confirmation d'abonnement

    event = Event(type="message.created", data={"server_id": "abc", "channel_id": "c1"})
    assert await EventPublisher(redis).publish(topic, event) is True

    message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1)
    assert message["channel"] == topic
    assert Event.from_json(message["data"]) == event
    await pubsub.aclose()


async def test_publication_sans_abonne_reussit(redis):
    assert await EventPublisher(redis).publish("server:vide", Event(type="a")) is True


async def test_redis_indisponible_renvoie_false_sans_lever(server, redis, caplog):
    server.connected = False
    event = Event(type="message.created")

    with caplog.at_level("WARNING"):
        assert await EventPublisher(redis).publish("server:abc", event) is False

    record = next(r for r in caplog.records if r.message == "event_publish_failed")
    # Format de querelle_common.logs : les champs passent par extra={"fields": {...}}
    # et apparaissent dans le log JSON.
    log = json.loads(JsonFormatter("chat").format(record))
    assert log["level"] == "WARNING"
    assert log["topic"] == "server:abc"
    assert log["event_type"] == "message.created"
    assert log["event_id"] == str(event.id)
    assert "error" in log


async def test_redis_injoignable_echoue_vite():
    # Vrai client, port fermé : la publication doit échouer vite, sans exception.
    client = create_redis("redis://127.0.0.1:1/0")
    start = time.monotonic()
    assert await EventPublisher(client).publish("server:abc", Event(type="a")) is False
    assert time.monotonic() - start < 2
    await client.aclose()


def test_create_redis_configure_les_timeouts():
    client = create_redis("redis://redis:6379/0")
    kwargs = client.connection_pool.connection_kwargs
    assert kwargs["socket_timeout"] == 0.5
    assert kwargs["socket_connect_timeout"] == 0.5
    assert kwargs["decode_responses"] is True
