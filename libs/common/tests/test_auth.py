import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from uuid import uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI
from fastapi.testclient import TestClient
from jwt.algorithms import RSAAlgorithm

from querelle_common import auth
from querelle_common.auth import (
    AccessTokenVerifier,
    CurrentUser,
    InvalidToken,
    KeysUnavailable,
    Principal,
)

USER_ID = uuid4()


def new_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


KEY, OTHER_KEY = new_key(), new_key()


@pytest.fixture
def anyio_backend():
    return "asyncio"


class AuthServer:
    """Faux service auth : un vrai serveur HTTP qui publie des clés."""

    def __init__(self):
        self.keys = {"key-1": KEY}
        self.status = 200
        self.calls = 0
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                fake.calls += 1
                self.send_response(fake.status)
                self.end_headers()
                self.wfile.write(json.dumps(fake.jwks()).encode())

            def log_message(self, *args):
                pass

        self.http = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.http.server_port}/jwks.json"
        threading.Thread(target=self.http.serve_forever, args=(0.01,), daemon=True).start()

    def jwks(self):
        return {
            "keys": [
                {
                    **RSAAlgorithm.to_jwk(key.public_key(), as_dict=True),
                    "kid": kid,
                    "alg": "RS256",
                }
                for kid, key in self.keys.items()
            ]
        }


@pytest.fixture
def server():
    server = AuthServer()
    yield server
    server.http.shutdown()
    server.http.server_close()


@pytest.fixture
def verifier(server):
    return AccessTokenVerifier(server.url)


@pytest.fixture
def clock(monkeypatch):
    """Horloge du cache, qu'on avance à la main."""

    class Clock:
        now = 1000.0

    monkeypatch.setattr(auth, "monotonic", lambda: Clock.now)
    return Clock


def make_token(key=KEY, kid="key-1", algorithm="RS256", without=None, **changes):
    claims = {
        "iss": "querelle-auth",
        "aud": "querelle",
        "sub": str(USER_ID),
        "username": "raph",
        "exp": time.time() + 900,
        **changes,
    }
    claims.pop(without, None)
    return jwt.encode(claims, key, algorithm=algorithm, headers={"kid": kid} if kid else None)


async def test_valid_token_gives_the_user(verifier):
    assert await verifier.verify(make_token()) == Principal(user_id=USER_ID, username="raph")


@pytest.mark.parametrize(
    "token",
    [
        pytest.param("", id="vide"),
        pytest.param("pas-un-jwt", id="illisible"),
        pytest.param(make_token(key=OTHER_KEY), id="signé par une autre clé"),
        pytest.param(make_token(kid=None), id="sans kid"),
        pytest.param(make_token(key="", algorithm="none"), id="alg none"),
        pytest.param(make_token(key="x" * 32, algorithm="HS256"), id="alg HS256"),
        pytest.param(make_token(iss="pirate"), id="mauvais émetteur"),
        pytest.param(make_token(aud="autre"), id="mauvais destinataire"),
        pytest.param(make_token(exp=time.time() - 60), id="expiré"),
        pytest.param(make_token(sub="pas-un-uuid"), id="sub invalide"),
        pytest.param(make_token(username=42), id="username invalide"),
        *(
            pytest.param(make_token(without=claim), id=f"sans {claim}")
            for claim in ("iss", "aud", "sub", "exp", "username")
        ),
    ],
)
async def test_bad_token_is_refused(verifier, token):
    with pytest.raises(InvalidToken):
        await verifier.verify(token)


async def test_small_clock_difference_is_accepted(verifier):
    await verifier.verify(make_token(exp=time.time() - 10))


async def test_keys_are_fetched_once(verifier, server):
    for _ in range(3):
        await verifier.verify(make_token())

    assert server.calls == 1


async def test_keys_are_refreshed_after_5_minutes(verifier, server, clock):
    await verifier.verify(make_token())
    server.keys = {"key-2": OTHER_KEY}

    clock.now += 301

    with pytest.raises(InvalidToken):  # key-1 n'est plus publiée
        await verifier.verify(make_token())


async def test_new_key_is_found_before_5_minutes(verifier, server, clock):
    await verifier.verify(make_token())
    server.keys["key-2"] = OTHER_KEY

    clock.now += 6

    await verifier.verify(make_token(key=OTHER_KEY, kid="key-2"))


async def test_unknown_keys_do_not_flood_auth(verifier, server):
    await verifier.verify(make_token())

    for number in range(10):
        with pytest.raises(InvalidToken):
            await verifier.verify(make_token(kid=f"inconnue-{number}"))

    assert server.calls == 1


async def test_known_keys_still_work_when_auth_is_down(verifier, server, clock):
    await verifier.verify(make_token())
    server.status = 500

    clock.now += 301

    await verifier.verify(make_token())


async def test_auth_down_from_the_start_is_not_an_invalid_token(verifier, server):
    server.status = 500

    with pytest.raises(KeysUnavailable):
        await verifier.verify(make_token())


async def test_auth_coming_back_is_noticed(verifier, server, clock):
    server.status = 500
    with pytest.raises(KeysUnavailable):
        await verifier.verify(make_token())
    server.status = 200

    clock.now += 6

    await verifier.verify(make_token())


@pytest.fixture
def client(verifier):
    """Un service quelconque, avec une route protégée."""
    app = FastAPI()
    app.state.token_verifier = verifier

    @app.get("/whoami")
    async def whoami(user: CurrentUser):
        return {"user_id": user.user_id, "username": user.username}

    return TestClient(app)


def test_protected_route_receives_the_user(client):
    response = client.get("/whoami", headers={"Authorization": f"Bearer {make_token()}"})

    assert response.status_code == 200
    assert response.json() == {"user_id": str(USER_ID), "username": "raph"}


@pytest.mark.parametrize(
    "headers",
    [
        pytest.param({}, id="sans en-tête"),
        pytest.param({"Authorization": "Bearer faux"}, id="faux token"),
        pytest.param({"Authorization": f"Basic {make_token()}"}, id="pas Bearer"),
        pytest.param({"Authorization": make_token()}, id="token seul"),
    ],
)
def test_protected_route_answers_401(client, headers):
    response = client.get("/whoami", headers=headers)

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_protected_route_answers_503_when_keys_are_unavailable(client, server):
    server.status = 500

    response = client.get("/whoami", headers={"Authorization": f"Bearer {make_token()}"})

    assert response.status_code == 503


async def test_verifier_with_given_keys_never_calls_auth(server, clock, caplog):
    verifier = AccessTokenVerifier.with_jwks(server.jwks())

    await verifier.verify(make_token())
    clock.now += 3600
    await verifier.verify(make_token())
    with pytest.raises(InvalidToken):
        await verifier.verify(make_token(kid="inconnue"))

    assert server.calls == 0
    assert not caplog.records  # pas de « jwks_fetch_failed »
