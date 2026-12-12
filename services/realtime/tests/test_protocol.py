from uuid import uuid4

import pytest

from app.protocol import (
    Auth,
    BadMessage,
    Subscribe,
    Unsubscribe,
    error,
    parse_client_message,
)


def test_parse_each_operation():
    server_id = uuid4()

    assert parse_client_message('{"op": "auth", "token": "t"}') == Auth(
        op="auth", token="t"
    )
    assert parse_client_message(
        f'{{"op": "subscribe", "server_id": "{server_id}"}}'
    ) == Subscribe(op="subscribe", server_id=server_id)
    assert parse_client_message(
        f'{{"op": "unsubscribe", "server_id": "{server_id}"}}'
    ) == Unsubscribe(op="unsubscribe", server_id=server_id)


@pytest.mark.parametrize(
    "raw",
    [
        "pas du json",
        '{"op": "send", "content": "salut"}',  # aucun message métier sur la WebSocket
        '{"op": "auth"}',
        '{"op": "auth", "token": ""}',
        '{"op": "subscribe", "server_id": "pas-un-uuid"}',
        '{"token": "t"}',
        "[]",
    ],
)
def test_unreadable_messages_are_rejected(raw):
    with pytest.raises(BadMessage):
        parse_client_message(raw)


def test_error_message():
    server_id = uuid4()

    assert error("forbidden", server_id) == {
        "op": "error",
        "code": "forbidden",
        "server_id": str(server_id),
    }
    assert error("bad_request") == {
        "op": "error",
        "code": "bad_request",
        "server_id": None,
    }
