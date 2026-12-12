"""Tests contre le vrai Redis du docker compose (docker compose up -d redis).

Ignorés si Redis n'est pas joignable : les autres tests utilisent fakeredis.
"""

import asyncio
import os

import pytest
from redis.exceptions import RedisError

from querelle_common.events import (
    Event,
    EventPublisher,
    EventSubscriber,
    create_redis,
    create_subscriber_redis,
    server_topic,
)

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


@pytest.fixture
async def subscriber_redis(redis):
    # Dépend de `redis` : ignoré lui aussi si Redis n'est pas joignable.
    client = create_subscriber_redis(REDIS_URL)
    yield client
    await client.aclose()


async def test_subscriber_confirme_puis_recoit(redis, subscriber_redis):
    topic = server_topic("integration-subscriber")
    received = asyncio.Queue()

    async def on_lost():
        pass

    sub = EventSubscriber(subscriber_redis)
    task = asyncio.create_task(sub.run(lambda t, e: received.put((t, e)), on_lost))
    try:
        await sub.subscribe(topic)
        # Abonnement confirmé : le PUBLISH qui suit est forcément reçu.
        event = Event(
            type="member.removed", data={"server_id": "integration-subscriber"}
        )
        assert await redis.publish(topic, event.to_json()) == 1
        async with asyncio.timeout(2):
            assert await received.get() == (topic, event)
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        await sub.aclose()


async def test_subscriber_detecte_la_coupure(redis, subscriber_redis):
    topic = server_topic("integration-coupure")
    lost = asyncio.Event()

    async def handler(t, e):
        pass

    async def on_lost():
        lost.set()

    sub = EventSubscriber(subscriber_redis)
    task = asyncio.create_task(sub.run(handler, on_lost))
    try:
        await sub.subscribe(topic)
        # Redis ferme la connexion d'abonnement, comme lors d'un redémarrage.
        await redis.client_kill_filter(_type="pubsub")
        async with asyncio.timeout(3):
            await lost.wait()
        assert sub.topics == frozenset()
        # Redis est toujours là : on peut se réabonner.
        await sub.subscribe(topic)
        assert sub.topics == {topic}
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        await sub.aclose()
