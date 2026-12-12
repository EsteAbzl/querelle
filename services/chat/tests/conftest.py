from types import SimpleNamespace
from uuid import uuid4

import httpx2
import pytest
from querelle_common.auth import Principal, current_user
from querelle_common.events.service import get_publisher
from querelle_common.events.testing import RecordingPublisher
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings
from app.db import get_db
from app.main import app
from app.models import Base, Channel, Membership, Server


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def engine():
    """Connexion à chat_test_db, avec des tables vides à chaque test."""
    engine = create_async_engine(settings.database_url.set(database="chat_test_db"))
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
        await connection.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest.fixture
async def session(engine):
    async with AsyncSession(engine, expire_on_commit=False) as session:
        yield session


@pytest.fixture
def events():
    """Les événements publiés pendant le test, sans Redis."""
    return RecordingPublisher()


@pytest.fixture
def login():
    """login(user_id, username) : les requêtes suivantes sont faites en son nom."""

    def login(user_id, username="raph"):
        principal = Principal(user_id=user_id, username=username)
        app.dependency_overrides[current_user] = lambda: principal

    return login


@pytest.fixture
async def client(engine, events):
    """Client HTTP branché sur l'application, avec la base de test et sans Redis.

    Sans appel à login, les routes /api répondent 401 comme pour un vrai visiteur.
    """
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async def test_db():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = test_db
    app.dependency_overrides[get_publisher] = lambda: events
    transport = httpx2.ASGITransport(app=app)
    async with httpx2.AsyncClient(
        transport=transport, base_url="http://testserver"
    ) as client:
        yield client
    app.dependency_overrides.clear()


@pytest.fixture
async def server(session):
    """Un serveur enregistré, avec un admin, un membre et un channel general."""
    server = Server(name="Querelle")
    session.add(server)
    await session.flush()
    admin_id, user_id = uuid4(), uuid4()
    general = Channel(server_id=server.id, name="general")
    session.add_all(
        [
            Membership(
                server_id=server.id, user_id=admin_id, username="admin", role="admin"
            ),
            Membership(
                server_id=server.id, user_id=user_id, username="user", role="user"
            ),
            general,
        ]
    )
    await session.commit()
    return SimpleNamespace(
        id=server.id, admin_id=admin_id, user_id=user_id, channel_id=general.id
    )
