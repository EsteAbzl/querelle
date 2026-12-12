"""Membre exclu ou parti, serveur supprimé (ADR-0010)."""

from querelle_common.events import server_topic
from support import (
    ALICE,
    OTHER_SERVER,
    SERVER,
    assert_still_open,
    auth,
    eventually,
    subscribe,
)


def removed(server_id):
    return {"op": "unsubscribed", "server_id": str(server_id), "reason": "removed"}


def join(websocket, token, *server_ids):
    websocket.send_json(auth(token))
    for server_id in server_ids:
        websocket.send_json(subscribe(server_id))
        assert websocket.receive_json()["op"] == "subscribed"


def topics(app):
    return app.state.event_subscriber.topics


def test_a_removed_member_is_unsubscribed_and_others_are_told(client, publish):
    with (
        client.websocket_connect("/ws") as alice,
        client.websocket_connect("/ws") as bob,
    ):
        join(alice, "alice", SERVER, OTHER_SERVER)
        join(bob, "bob", SERVER)

        publish(SERVER, type="member.removed", user_id=str(ALICE))

        assert alice.receive_json() == removed(SERVER)
        assert bob.receive_json() == {
            "op": "event",
            "type": "member.removed",
            "data": {"server_id": str(SERVER), "user_id": str(ALICE)},
        }

        # Alice ne reçoit plus rien de SERVER (Redis garde l'ordre).
        publish(SERVER, content="pas pour alice")
        publish(OTHER_SERVER, content="pour alice")
        assert alice.receive_json()["data"]["content"] == "pour alice"
        assert bob.receive_json()["data"]["content"] == "pas pour alice"


def test_a_deleted_server_unsubscribes_everyone_and_frees_the_topic(
    client, app, publish
):
    with (
        client.websocket_connect("/ws") as alice,
        client.websocket_connect("/ws") as bob,
    ):
        join(alice, "alice", SERVER, OTHER_SERVER)
        join(bob, "bob", SERVER)

        publish(SERVER, type="server.deleted")

        assert alice.receive_json() == removed(SERVER)
        assert bob.receive_json() == removed(SERVER)
        assert topics(app) == {server_topic(OTHER_SERVER)}

        # server.deleted n'est pas relayé : le prochain message d'alice
        # est celui d'OTHER_SERVER.
        publish(OTHER_SERVER, content="suite")
        assert alice.receive_json()["data"]["content"] == "suite"


def test_a_removal_during_the_membership_check_cancels_the_subscribe(
    client, app, publish
):
    membership = app.state.membership
    membership.slow = 0.5
    with client.websocket_connect("/ws") as alice:
        alice.send_json(auth("alice"))
        alice.send_json(subscribe(SERVER))
        # Redis est confirmé avant la question à chat : l'événement arrive.
        assert membership.asked.wait(2)
        publish(SERVER, type="member.removed", user_id=str(ALICE))

        assert alice.receive_json() == {
            "op": "error",
            "code": "forbidden",
            "server_id": str(SERVER),
        }
        eventually(lambda: topics(app) == frozenset())


def test_renewing_the_token_drops_servers_left_meanwhile(client, app, publish):
    with client.websocket_connect("/ws") as alice:
        join(alice, "alice", SERVER, OTHER_SERVER)
        # L'événement member.removed s'est perdu : chat seul le sait.
        app.state.membership.members[SERVER].discard(ALICE)

        alice.send_json(auth("alice"))

        assert alice.receive_json() == removed(SERVER)
        publish(SERVER, content="pas pour alice")
        publish(OTHER_SERVER, content="pour alice")
        assert alice.receive_json()["data"]["content"] == "pour alice"


def test_renewing_while_chat_is_down_keeps_the_subscriptions(client, app, publish):
    with client.websocket_connect("/ws") as alice:
        join(alice, "alice", SERVER)
        app.state.membership.down = True

        alice.send_json(auth("alice"))
        assert_still_open(alice)

        publish(SERVER, content="toujours là")
        assert alice.receive_json()["data"]["content"] == "toujours là"
