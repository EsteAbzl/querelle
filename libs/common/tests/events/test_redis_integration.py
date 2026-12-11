"""Tests contre le vrai Redis du docker compose (docker compose up -d redis).

Ignorés si Redis n'est pas joignable : les autres tests utilisent fakeredis.
"""

import os

import pytest
from redis.exceptions import RedisError

from querelle_common.events import Event, EventPublisher, create_redis, server_topic

# Port publié en local par le docker compose (127.0.0.1:6380).
REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6380/0")


@pytest.fixture
async def redis():
    client = create_redis(REDIS_URL)
    try:
        await client.ping()
    except (RedisError, OSError):
        await client.aclose()
        pytest.skip(f"Redis non joignable sur {REDIS_URL} (docker compose up -d redis)")
    yield client
    await client.aclose()


async def test_publication_recue_par_un_abonne(redis):
    topic = server_topic("integration-test")
    pubsub = redis.pubsub()
    await pubsub.subscribe(topic)
    await pubsub.get_message(timeout=1)  # confirmation d'abonnement

    event = Event(type="message.created", data={"server_id": "integration-test"})
    assert await EventPublisher(redis).publish(topic, event) is True

    message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=2)
    assert message is not None
    assert Event.from_json(message["data"]) == event
    await pubsub.aclose()


async def test_un_seul_abonne_compte(redis):
    # PUBLISH renvoie le nombre d'abonnés : vérifie qu'on parle bien au même Redis.
    topic = server_topic("integration-count")
    pubsub = redis.pubsub()
    await pubsub.subscribe(topic)
    await pubsub.get_message(timeout=1)

    assert await redis.publish(topic, Event(type="a").to_json()) == 1
    await pubsub.aclose()
