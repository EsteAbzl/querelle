"""Faux services et petits outils partagés par les tests de la WebSocket."""

import asyncio
import threading
import time
from uuid import uuid4

import pytest
from fastapi.websockets import WebSocketDisconnect
from querelle_common.auth import InvalidToken, KeysUnavailable

from app.membership import Membership
from app.tokens import AuthenticatedUser

ALICE = uuid4()
BOB = uuid4()

SERVER = uuid4()  # alice et bob en sont membres
OTHER_SERVER = uuid4()  # alice et bob en sont membres
BOB_ONLY = uuid4()  # seul bob en est membre
CHAT_DOWN = uuid4()  # chat ne répond pas pour ce serveur


class FakeChecker:
    """Remplace TokenChecker : chaque token de test correspond à un cas."""

    async def check(self, token):
        now = time.time()
        if token == "alice":
            return AuthenticatedUser(ALICE, "alice", now + 3600)
        if token == "alice-short":
            return AuthenticatedUser(ALICE, "alice", now + 0.5)
        if token == "bob":
            return AuthenticatedUser(BOB, "bob", now + 3600)
        if token == "keys-down":
            raise KeysUnavailable
        raise InvalidToken


class FakeMembership:
    """Remplace MembershipClient : chat tel qu'il répondrait.

    Les tests peuvent changer members, couper chat (down) ou ralentir la
    réponse (slow) pour publier un événement pendant la vérification.
    """

    def __init__(self):
        self.members = {
            SERVER: {ALICE, BOB},
            OTHER_SERVER: {ALICE, BOB},
            BOB_ONLY: {BOB},
        }
        self.down = False
        self.slow = 0.0  # secondes d'attente avant de répondre
        self.asked = threading.Event()  # une question est arrivée

    async def check(self, server_id, user_id):
        self.asked.set()
        await asyncio.sleep(self.slow)
        if self.down or server_id == CHAT_DOWN:
            return Membership.UNAVAILABLE
        if user_id in self.members.get(server_id, ()):
            return Membership.MEMBER
        return Membership.NOT_MEMBER

    async def aclose(self):
        pass


def auth(token):
    return {"op": "auth", "token": token}


def subscribe(server_id):
    return {"op": "subscribe", "server_id": str(server_id)}


def unsubscribe(server_id):
    return {"op": "unsubscribe", "server_id": str(server_id)}


def assert_closed_with(websocket, code):
    with pytest.raises(WebSocketDisconnect) as closed:
        websocket.receive_json()
    assert closed.value.code == code


def assert_still_open(websocket):
    # Un message illisible reçoit une erreur : la connexion est toujours là.
    websocket.send_text("ping ?")
    assert websocket.receive_json() == {
        "op": "error",
        "code": "bad_request",
        "server_id": None,
    }


def eventually(condition, timeout=3.0):
    """Attend qu'une condition devienne vraie (l'app tourne dans un autre thread)."""
    deadline = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < deadline, "condition jamais vraie"
        time.sleep(0.01)
