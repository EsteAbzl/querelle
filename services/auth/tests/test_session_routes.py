import httpx2
import jwt
import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.db import get_db
from app.main import app
from app.models import User
from app.sessions import create_session


@pytest.fixture
async def client(engine):
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async def test_db():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = test_db
    # https : le navigateur, et donc le client de test, n'envoie un cookie Secure qu'en HTTPS.
    transport = httpx2.ASGITransport(app=app)
    async with httpx2.AsyncClient(transport=transport, base_url="https://testserver") as client:
        yield client
    app.dependency_overrides.clear()


@pytest.fixture
async def refresh_token(session):
    user = User(google_sub="google-1", username="raph")
    session.add(user)
    await session.commit()
    return await create_session(session, user)


async def refresh(client, token=None):
    """Appelle /refresh avec exactement ce cookie, comme un navigateur qui ne garde que lui."""
    client.cookies.clear()
    if token:
        client.cookies.set("refresh_token", token, path="/api/auth")
    return await client.post("/api/auth/refresh")


def set_cookie_header(response):
    return response.headers.get("set-cookie", "")


async def test_refresh_gives_an_access_token(client, refresh_token):
    response = await refresh(client, refresh_token)

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "Bearer"
    assert body["expires_in"] == 900
    assert jwt.decode(body["access_token"], options={"verify_signature": False})["username"] == "raph"
    assert response.headers["cache-control"] == "no-store"


async def test_refresh_replaces_the_cookie(client, refresh_token):
    response = await refresh(client, refresh_token)

    new_token = response.cookies["refresh_token"]
    assert new_token != refresh_token
    assert (await refresh(client, new_token)).status_code == 200


async def test_cookie_is_out_of_reach_of_javascript_and_other_sites(client, refresh_token):
    header = set_cookie_header(await refresh(client, refresh_token)).lower()

    for attribute in ("httponly", "secure", "samesite=strict", "path=/api/auth", "max-age=604800"):
        assert attribute in header


async def test_second_tab_gets_an_access_token_without_new_cookie(client, refresh_token):
    await refresh(client, refresh_token)

    response = await refresh(client, refresh_token)

    assert response.status_code == 200
    assert "refresh_token" not in set_cookie_header(response)


@pytest.mark.parametrize("token", [None, "inconnu"])
async def test_refresh_without_valid_cookie_answers_401_and_clears_it(client, token):
    response = await refresh(client, token)

    assert response.status_code == 401
    assert 'refresh_token=""' in set_cookie_header(response)
    assert "path=/api/auth" in set_cookie_header(response).lower()


async def test_logout_ends_the_session(client, refresh_token):
    client.cookies.clear()
    client.cookies.set("refresh_token", refresh_token, path="/api/auth")

    response = await client.post("/api/auth/logout")

    assert response.status_code == 204
    assert 'refresh_token=""' in set_cookie_header(response)
    assert (await refresh(client, refresh_token)).status_code == 401


async def test_logout_without_cookie_still_succeeds(client):
    assert (await client.post("/api/auth/logout")).status_code == 204
