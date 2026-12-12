from urllib.parse import parse_qs, urlsplit

import pytest
from pydantic import SecretStr

from app.config import settings


@pytest.fixture
def google_configured(monkeypatch):
    monkeypatch.setattr(settings, "google_client_id", "client-id.apps.googleusercontent.com")
    monkeypatch.setattr(settings, "google_client_secret", SecretStr("client-secret"))


async def test_login_redirects_to_google(client, google_configured):
    response = await client.get("/api/auth/google/login")

    assert response.status_code == 302
    url = urlsplit(response.headers["location"])
    assert f"{url.scheme}://{url.netloc}{url.path}" == "https://accounts.google.com/o/oauth2/v2/auth"
    query = {key: values[0] for key, values in parse_qs(url.query).items()}
    assert query["client_id"] == "client-id.apps.googleusercontent.com"
    assert query["response_type"] == "code"
    assert query["redirect_uri"] == f"{settings.public_base_url}/api/auth/google/callback"
    # openid seulement : on ne demande ni l'e-mail ni le nom.
    assert query["scope"] == "openid"
    assert query["state"] and query["nonce"]


async def test_each_login_gets_its_own_state(client, google_configured):
    def state_of(response):
        return parse_qs(urlsplit(response.headers["location"]).query)["state"][0]

    first = await client.get("/api/auth/google/login")
    second = await client.get("/api/auth/google/login")

    assert state_of(first) != state_of(second)


async def test_login_remembers_state_in_a_protected_cookie(client, google_configured):
    response = await client.get("/api/auth/google/login")

    header = response.headers["set-cookie"].lower()
    for attribute in ("httponly", "secure", "samesite=lax", "path=/api/auth/google"):
        assert attribute in header


async def test_login_answers_503_when_google_is_not_configured(client, monkeypatch):
    monkeypatch.setattr(settings, "google_client_id", "")

    response = await client.get("/api/auth/google/login")

    assert response.status_code == 503
