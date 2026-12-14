import asyncio
import json

import fakeredis
import pytest

from querelle_common.events import (
    Event,
    EventSubscriber,
    SubscribeFailed,
    create_subscriber_redis,
    server_topic,
)
from querelle_common.logs import JsonFormatter, request_id_var

TOPIC = server_topic("abc")


async def eventually(condition, timeout=2.0):
    # Attend qu'une condition devienne vraie (la boucle tourne dans une autre tâche).
    async with asyncio.timeout(timeout):
        while not condition():
            await asyncio.sleep(0.01)


class Recorder:
    """Handler et on_connection_lost de test : garde ce que l'abonné leur passe."""

    def __init__(self):
        self.events: list[tuple[str, Event]] = []
        self.lost = 0

    async def handler(self, topic, event):
        self.events.append((topic, event))

    async def on_connection_lost(self):
        self.lost += 1


@pytest.fixture
def server():
    return fakeredis.FakeServer()


@pytest.fixture
async def redis(server):
    client = fakeredis.FakeAsyncRedis(server=server, decode_responses=True)
    yield client
    await client.aclose()


@pytest.fixture
def recorder():
    return Recorder()


@pytest.fixture
async def subscriber(redis, recorder):
    sub = EventSubscriber(redis, confirm_timeout=0.5, ping_interval=0.2)
    task = asyncio.create_task(sub.run(recorder.handler, recorder.on_connection_lost))
    yield sub
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    await sub.aclose()


async def test_subscribe_attend_la_confirmation_de_redis(subscriber, redis):
    await subscriber.subscribe(TOPIC)

    # Dès le retour de subscribe, Redis compte bien l'abonné.
    assert subscriber.topics == {TOPIC}
    assert await redis.pubsub_numsub(TOPIC) == [(TOPIC, 1)]


async def test_l_evenement_publie_arrive_au_handler(subscriber, redis, recorder):
    await subscriber.subscribe(TOPIC)
    event = Event(type="message.created", data={"server_id": "abc"})

    await redis.publish(TOPIC, event.to_json())

    await eventually(lambda: recorder.events)
    assert recorder.events == [(TOPIC, event)]


async def test_le_handler_voit_le_request_id_de_l_evenement(redis):
    seen = []

    async def handler(topic, event):
        seen.append(request_id_var.get())

    async def on_lost():
        pass

    sub = EventSubscriber(redis, confirm_timeout=0.5)
    task = asyncio.create_task(sub.run(handler, on_lost))
    await sub.subscribe(TOPIC)

    await redis.publish(TOPIC, Event(type="a", request_id="req-1").to_json())
    await redis.publish(TOPIC, Event(type="b").to_json())
    await eventually(lambda: len(seen) == 2)

    assert seen == ["req-1", None]
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    await sub.aclose()


async def test_sans_boucle_run_le_subscribe_echoue(redis):
    # Personne ne lit la confirmation : subscribe ne doit pas bloquer pour toujours.
    sub = EventSubscriber(redis, confirm_timeout=0.2)
    with pytest.raises(SubscribeFailed):
        await sub.subscribe(TOPIC)
    assert sub.topics == frozenset()
    await sub.aclose()


async def test_deux_subscribe_simultanes_partagent_l_abonnement(subscriber, redis):
    await asyncio.gather(subscriber.subscribe(TOPIC), subscriber.subscribe(TOPIC))

    assert subscriber.topics == {TOPIC}
    assert await redis.pubsub_numsub(TOPIC) == [(TOPIC, 1)]


async def test_apres_unsubscribe_plus_rien_n_arrive(subscriber, redis, recorder):
    await subscriber.subscribe(TOPIC)
    await subscriber.unsubscribe(TOPIC)

    # Même si le message part avant que Redis traite l'UNSUBSCRIBE, l'abonné l'ignore.
    await redis.publish(TOPIC, Event(type="a").to_json())
    await asyncio.sleep(0.2)

    assert subscriber.topics == frozenset()
    assert recorder.events == []


async def test_se_reabonner_apres_avoir_tout_quitte(subscriber, redis, recorder):
    # Il n'y a plus de topic permanent : l'abonné doit supporter zéro abonnement.
    await subscriber.subscribe(TOPIC)
    await subscriber.unsubscribe(TOPIC)
    await subscriber.subscribe(TOPIC)

    event = Event(type="a")
    await redis.publish(TOPIC, event.to_json())
    await eventually(lambda: recorder.events)
    assert recorder.events == [(TOPIC, event)]


async def test_un_message_invalide_est_ignore_et_journalise(
    subscriber, redis, recorder, caplog
):
    await subscriber.subscribe(TOPIC)
    valid = Event(type="a")

    with caplog.at_level("WARNING"):
        await redis.publish(TOPIC, "pas du json")
        await redis.publish(TOPIC, valid.to_json())
        await eventually(lambda: recorder.events)

    assert recorder.events == [(TOPIC, valid)]
    record = next(r for r in caplog.records if r.message == "event_invalid")
    log = json.loads(JsonFormatter("realtime").format(record))
    assert log["topic"] == TOPIC
    assert "error" in log


async def test_une_erreur_du_handler_ne_coupe_pas_la_reception(redis, caplog):
    received = []

    async def handler(topic, event):
        if event.type == "boom":
            raise RuntimeError("bug du handler")
        received.append(event)

    async def on_lost():
        pass

    sub = EventSubscriber(redis, confirm_timeout=0.5)
    task = asyncio.create_task(sub.run(handler, on_lost))
    await sub.subscribe(TOPIC)

    with caplog.at_level("ERROR"):
        await redis.publish(TOPIC, Event(type="boom").to_json())
        await redis.publish(TOPIC, Event(type="ok").to_json())
        await eventually(lambda: received)

    assert [e.type for e in received] == ["ok"]
    assert any(r.message == "event_handler_failed" for r in caplog.records)
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    await sub.aclose()


async def test_perte_de_redis_previent_realtime_puis_repart(
    server, subscriber, recorder
):
    await subscriber.subscribe(TOPIC)

    server.connected = False
    await eventually(lambda: recorder.lost == 1)
    # Plus d'abonnement : realtime ferme les WebSockets (4003),
    # puis les clients se réabonnent.
    assert subscriber.topics == frozenset()

    server.connected = True
    await subscriber.subscribe(TOPIC)
    assert subscriber.topics == {TOPIC}


async def test_subscribe_pendant_que_redis_est_injoignable(
    server, subscriber, recorder
):
    server.connected = False
    with pytest.raises(SubscribeFailed):
        await subscriber.subscribe(TOPIC)

    # Redis revient : l'échec précédent ne doit pas déclencher de fausse coupure.
    server.connected = True
    await subscriber.subscribe(TOPIC)
    await asyncio.sleep(0.3)
    assert subscriber.topics == {TOPIC}
    assert recorder.lost == 0


def test_create_subscriber_redis_ne_se_reconnecte_pas_en_silence():
    client = create_subscriber_redis("redis://redis:6379/0")
    kwargs = client.connection_pool.connection_kwargs
    assert kwargs["socket_timeout"] is None
    assert kwargs["health_check_interval"] == 0
    assert kwargs["retry"].get_retries() == 0
    assert kwargs["decode_responses"] is True
