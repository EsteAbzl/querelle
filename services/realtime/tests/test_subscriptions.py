import fakeredis
import pytest
from querelle_common.events import Event, server_topic
from support import (
    BOB_ONLY,
    CHAT_DOWN,
    OTHER_SERVER,
    SERVER,
    assert_closed_with,
    auth,
    eventually,
    subscribe,
    unsubscribe,
)

from app.connection import ClientConnection
from app.protocol import CloseCode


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


def topics(app):
    """Les topics Redis auxquels l'instance est abonnée."""
    return app.state.event_subscriber.topics


def subscribed(server_id):
    return {"op": "subscribed", "server_id": str(server_id)}


def error(code, server_id):
    return {"op": "error", "code": code, "server_id": str(server_id)}


def test_a_member_is_subscribed_and_receives_events(client, app, publish):
    with client.websocket_connect("/ws") as websocket:
        websocket.send_json(auth("alice"))
        websocket.send_json(subscribe(SERVER))
        assert websocket.receive_json() == subscribed(SERVER)
        assert topics(app) == {server_topic(SERVER)}

        publish(SERVER, content="salut")

        assert websocket.receive_json() == {
            "op": "event",
            "type": "message.created",
            "data": {"server_id": str(SERVER), "content": "salut"},
        }


def test_a_non_member_is_refused_and_the_topic_released(client, app):
    with client.websocket_connect("/ws") as websocket:
        websocket.send_json(auth("alice"))
        websocket.send_json(subscribe(BOB_ONLY))
        assert websocket.receive_json() == error("forbidden", BOB_ONLY)
        assert topics(app) == frozenset()


def test_chat_down_gives_unavailable(client, app):
    with client.websocket_connect("/ws") as websocket:
        websocket.send_json(auth("alice"))
        websocket.send_json(subscribe(CHAT_DOWN))
        assert websocket.receive_json() == error("unavailable", CHAT_DOWN)
        assert topics(app) == frozenset()


def test_redis_down_gives_unavailable(client, redis_server):
    redis_server.connected = False
    with client.websocket_connect("/ws") as websocket:
        websocket.send_json(auth("alice"))
        websocket.send_json(subscribe(SERVER))
        assert websocket.receive_json() == error("unavailable", SERVER)


def test_subscribing_twice_is_harmless(client, app):
    with client.websocket_connect("/ws") as websocket:
        websocket.send_json(auth("alice"))
        websocket.send_json(subscribe(SERVER))
        websocket.send_json(subscribe(SERVER))
        assert websocket.receive_json() == subscribed(SERVER)
        assert websocket.receive_json() == subscribed(SERVER)
        assert topics(app) == {server_topic(SERVER)}


def test_events_only_go_to_subscribers_of_that_server(client, publish):
    with client.websocket_connect("/ws") as websocket:
        websocket.send_json(auth("alice"))
        websocket.send_json(subscribe(SERVER))
        websocket.send_json(subscribe(OTHER_SERVER))
        websocket.receive_json()
        websocket.receive_json()
        websocket.send_json(unsubscribe(SERVER))
        assert websocket.receive_json() == {
            "op": "unsubscribed",
            "server_id": str(SERVER),
            "reason": "requested",
        }

        # Redis garde l'ordre : si l'événement de SERVER était relayé,
        # il arriverait avant celui d'OTHER_SERVER.
        publish(SERVER, content="pas pour toi")
        publish(OTHER_SERVER, content="pour toi")

        assert websocket.receive_json()["data"]["content"] == "pour toi"


def test_the_topic_is_kept_until_the_last_listener_leaves(client, app, publish):
    with client.websocket_connect("/ws") as alice:
        with client.websocket_connect("/ws") as bob:
            for websocket, token in ((alice, "alice"), (bob, "bob")):
                websocket.send_json(auth(token))
                websocket.send_json(subscribe(SERVER))
                assert websocket.receive_json() == subscribed(SERVER)

            alice.send_json(unsubscribe(SERVER))
            alice.receive_json()
            assert topics(app) == {server_topic(SERVER)}  # bob écoute encore
            publish(SERVER, content="pour bob")
            assert bob.receive_json()["data"]["content"] == "pour bob"

        # bob a fermé sa connexion : plus personne n'écoute SERVER.
        eventually(lambda: topics(app) == frozenset())


def test_a_disconnected_client_releases_its_topics(client, app):
    with client.websocket_connect("/ws") as websocket:
        websocket.send_json(auth("alice"))
        websocket.send_json(subscribe(SERVER))
        websocket.receive_json()
    eventually(lambda: topics(app) == frozenset())


def test_losing_redis_closes_every_connection_with_4003(client, redis_server):
    with (
        client.websocket_connect("/ws") as subscribed_ws,
        client.websocket_connect("/ws") as idle_ws,
    ):
        subscribed_ws.send_json(auth("alice"))
        subscribed_ws.send_json(subscribe(SERVER))
        subscribed_ws.receive_json()
        idle_ws.send_json(auth("bob"))  # authentifié, abonné à rien
        idle_ws.send_text("ping ?")
        idle_ws.receive_json()  # bob est bien authentifié

        redis_server.connected = False  # coupure de Redis

        assert_closed_with(subscribed_ws, 4003)
        assert_closed_with(idle_ws, 4003)


async def test_a_client_too_slow_to_read_is_closed():
    # Personne ne vide la file : elle déborde.
    connection = ClientConnection(None, None, None, auth_timeout=1)
    for _ in range(connection._outbox.maxsize + 1):
        connection.send_text("{}")

    assert connection._stop_code is CloseCode.TRY_AGAIN_LATER
