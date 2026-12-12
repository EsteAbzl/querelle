import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt.algorithms import RSAAlgorithm
from pydantic import SecretStr
from sqlalchemy import select

from app import google
from app.config import settings
from app.models import RefreshToken, User

CLIENT_ID = "client-id.apps.googleusercontent.com"
GOOGLE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


class FakeGoogle:
    """Faux Google : un vrai serveur HTTP qui échange le code contre un id_token signé."""

    def __init__(self):
        self.claims = {}
        self.key = GOOGLE_KEY
        self.token_status = 200
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):  # échange du code
                self.reply(fake.token_status, {"access_token": "x", "token_type": "Bearer", "id_token": fake.id_token()})

            def do_GET(self):  # clés publiques de Google
                jwk = RSAAlgorithm.to_jwk(GOOGLE_KEY.public_key(), as_dict=True)
                self.reply(200, {"keys": [{**jwk, "kid": "google-key", "alg": "RS256", "use": "sig"}]})

            def reply(self, status, body):
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps(body).encode())

            def log_message(self, *args):
                pass

        self.http = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.http.server_port}"
        threading.Thread(target=self.http.serve_forever, args=(0.01,), daemon=True).start()

    def id_token(self):
        now = time.time()
        claims = {"iss": "https://accounts.google.com", "aud": CLIENT_ID, "sub": "google-123", "iat": now, "exp": now + 300, **self.claims}
        return jwt.encode(claims, self.key, algorithm="RS256", headers={"kid": "google-key"})


@pytest.fixture
def fake_google(monkeypatch):
    fake = FakeGoogle()
    monkeypatch.setitem(google.GOOGLE_ENDPOINTS, "access_token_url", f"{fake.url}/token")
    monkeypatch.setitem(google.GOOGLE_ENDPOINTS, "jwks_uri", f"{fake.url}/certs")
    monkeypatch.setattr(settings, "google_client_id", CLIENT_ID)
    monkeypatch.setattr(settings, "google_client_secret", SecretStr("client-secret"))
    yield fake
    fake.http.shutdown()
    fake.http.server_close()


async def start_login(client, fake_google):
    """Lance la connexion comme le navigateur, et prépare la réponse de Google."""
    response = await client.get("/api/auth/google/login")
    query = parse_qs(urlsplit(response.headers["location"]).query)
    fake_google.claims["nonce"] = query["nonce"][0]
    return query["state"][0]


async def callback(client, state, **params):
    return await client.get("/api/auth/google/callback", params={"code": "code-google", "state": state, **params})


async def test_first_login_creates_the_account_and_asks_for_a_username(client, fake_google, session):
    response = await callback(client, await start_login(client, fake_google))

    assert response.status_code == 302
    assert response.headers["location"] == "/onboarding/username"
    [user] = await session.scalars(select(User))
    assert user.google_sub == "google-123"
    assert user.username is None


async def test_login_opens_a_session(client, fake_google):
    await callback(client, await start_login(client, fake_google))

    response = await client.post("/api/auth/refresh")

    assert response.status_code == 200


async def test_next_login_finds_the_same_account(client, fake_google, session):
    session.add(User(google_sub="google-123", username="raph"))
    await session.commit()

    response = await callback(client, await start_login(client, fake_google))

    assert response.headers["location"] == "/"
    assert len(list(await session.scalars(select(User)))) == 1


async def refused(client, fake_google, session, response):
    assert response.status_code == 302
    assert response.headers["location"] == "/login?error=google"
    assert not list(await session.scalars(select(RefreshToken)))


async def test_wrong_state_is_refused(client, fake_google, session):
    await start_login(client, fake_google)

    await refused(client, fake_google, session, await callback(client, "autre-state"))


async def test_callback_without_login_is_refused(client, fake_google, session):
    await refused(client, fake_google, session, await callback(client, "state"))


@pytest.mark.parametrize(
    "claims",
    [
        pytest.param({"nonce": "autre"}, id="nonce"),
        pytest.param({"aud": "autre-application"}, id="aud"),
        pytest.param({"iss": "https://pirate.example"}, id="iss"),
        pytest.param({"exp": time.time() - 3600}, id="expiré"),
    ],
)
async def test_invalid_id_token_is_refused(client, fake_google, session, claims):
    state = await start_login(client, fake_google)
    fake_google.claims.update(claims)

    await refused(client, fake_google, session, await callback(client, state))


async def test_id_token_signed_by_another_key_is_refused(client, fake_google, session):
    state = await start_login(client, fake_google)
    fake_google.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    await refused(client, fake_google, session, await callback(client, state))


async def test_user_refusing_consent_is_sent_back_to_login(client, fake_google, session):
    state = await start_login(client, fake_google)

    response = await client.get("/api/auth/google/callback", params={"error": "access_denied", "state": state})

    await refused(client, fake_google, session, response)


async def test_google_failing_is_sent_back_to_login(client, fake_google, session):
    state = await start_login(client, fake_google)
    fake_google.token_status = 500

    await refused(client, fake_google, session, await callback(client, state))
