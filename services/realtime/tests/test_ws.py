import time
from uuid import uuid4

import pytest
from support import assert_closed_with, assert_still_open, auth


def test_no_auth_within_the_delay_closes_with_4001(client):
    with client.websocket_connect("/ws") as websocket:
        assert_closed_with(websocket, 4001)


@pytest.mark.parametrize(
    "first_message",
    [
        {"op": "subscribe", "server_id": str(uuid4())},
        {"op": "inconnu"},
        auth("faux-token"),
    ],
)
def test_anything_but_a_valid_auth_first_closes_with_4001(client, first_message):
    with client.websocket_connect("/ws") as websocket:
        websocket.send_json(first_message)
        assert_closed_with(websocket, 4001)


def test_unreadable_first_message_closes_with_4001(client):
    with client.websocket_connect("/ws") as websocket:
        websocket.send_text("pas du json")
        assert_closed_with(websocket, 4001)


def test_auth_unreachable_closes_with_1013(client):
    with client.websocket_connect("/ws") as websocket:
        websocket.send_json(auth("keys-down"))
        assert_closed_with(websocket, 1013)


def test_after_auth_a_bad_message_gets_an_error_and_keeps_the_connection(client):
    with client.websocket_connect("/ws") as websocket:
        websocket.send_json(auth("alice"))
        assert_still_open(websocket)
        websocket.send_bytes(b"\x00binaire")
        assert websocket.receive_json()["code"] == "bad_request"
        assert_still_open(websocket)


def test_expired_token_without_renewal_closes_with_4002(client):
    with client.websocket_connect("/ws") as websocket:
        websocket.send_json(auth("alice-short"))
        assert_closed_with(websocket, 4002)


def test_renewing_the_token_keeps_the_connection(client):
    with client.websocket_connect("/ws") as websocket:
        websocket.send_json(auth("alice-short"))
        websocket.send_json(auth("alice"))
        time.sleep(0.7)  # au-delà de l'expiration du premier token
        assert_still_open(websocket)


def test_renewing_with_another_user_closes_with_4004(client):
    with client.websocket_connect("/ws") as websocket:
        websocket.send_json(auth("alice"))
        websocket.send_json(auth("bob"))
        assert_closed_with(websocket, 4004)


def test_renewing_with_an_invalid_token_closes_with_4001(client):
    with client.websocket_connect("/ws") as websocket:
        websocket.send_json(auth("alice"))
        websocket.send_json(auth("faux-token"))
        assert_closed_with(websocket, 4001)
