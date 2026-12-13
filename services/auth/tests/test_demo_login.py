import logging

import httpx2
import pytest
from querelle_common.demo import ALICE
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.config import Settings, settings
from app.db import get_db
from app.main import create_app
from app.models import User
from app.seed import seed


async def make_client(engine, monkeypatch, demo_login):
    monkeypatch.setattr(settings, "auth_demo_login", demo_login)
    app = create_app()
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async def test_db():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = test_db
    transport = httpx2.ASGITransport(app=app)
    return httpx2.AsyncClient(transport=transport, base_url="https://testserver")


@pytest.fixture
async def demo_client(engine, monkeypatch):
    async with await make_client(engine, monkeypatch, demo_login=True) as client:
        yield client


async def test_demo_login_is_off_by_default():
    assert Settings.model_fields["auth_demo_login"].default is False


async def test_demo_login_does_not_exist_when_off(engine, monkeypatch):
    async with await make_client(engine, monkeypatch, demo_login=False) as client:
        response = await client.post("/api/auth/demo/login")

    assert response.status_code == 404


async def test_demo_login_creates_an_account_without_username(demo_client, session):
    response = await demo_client.post("/api/auth/demo/login")

    assert response.status_code == 201
    assert response.json() == {"needs_username": True}
    [user] = await session.scalars(select(User))
    assert user.google_sub.startswith("demo:")
    assert user.username is None


async def test_each_demo_login_is_a_new_account(demo_client, session):
    await demo_client.post("/api/auth/demo/login")
    await demo_client.post("/api/auth/demo/login")

    assert len(list(await session.scalars(select(User)))) == 2


async def test_demo_login_opens_a_session(demo_client):
    await demo_client.post("/api/auth/demo/login")

    # Le client renvoie le cookie reçu, comme un navigateur.
    response = await demo_client.post("/api/auth/refresh")

    assert response.status_code == 200
    assert response.json()["access_token"]


async def test_warning_is_logged_when_demo_login_is_on(engine, monkeypatch, caplog):
    async with await make_client(engine, monkeypatch, demo_login=True):
        pass

    assert any(
        record.levelno == logging.WARNING and "AUTH_DEMO_LOGIN" in record.message
        for record in caplog.records
    )


# --- Se connecter à un compte du seed ---


async def test_demo_login_opens_a_session_for_a_seeded_account(demo_client, session):
    await seed(session)

    response = await demo_client.post("/api/auth/demo/login", json={"username": "alice"})

    assert response.status_code == 200
    assert response.json() == {"needs_username": False}
    token = (await demo_client.post("/api/auth/refresh")).json()["access_token"]
    me = await demo_client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.json()["id"] == str(ALICE.id)
    assert me.json()["username"] == "alice"


async def test_demo_login_does_not_create_a_named_account(demo_client, session):
    response = await demo_client.post("/api/auth/demo/login", json={"username": "alice"})

    assert response.status_code == 404
    assert list(await session.scalars(select(User))) == []


async def test_demo_login_never_opens_a_google_account(demo_client, session):
    session.add(User(google_sub="google-123", username="raph"))
    await session.commit()

    response = await demo_client.post("/api/auth/demo/login", json={"username": "raph"})

    assert response.status_code == 404


async def test_demo_login_cannot_reach_a_throwaway_account(demo_client, session):
    await demo_client.post("/api/auth/demo/login")
    user = await session.scalar(select(User))
    throwaway = user.google_sub.removeprefix("demo:")

    response = await demo_client.post("/api/auth/demo/login", json={"username": throwaway})

    assert response.status_code == 422
