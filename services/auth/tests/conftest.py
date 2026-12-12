import httpx2
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings
from app.db import get_db
from app.main import app
from app.models import Base


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture(scope="session", autouse=True)
def signing_key(tmp_path_factory):
    """Clé jetable : les tests n'utilisent jamais la vraie clé privée."""
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    path = tmp_path_factory.mktemp("keys") / "jwt.pem"
    path.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    settings.jwt_private_key_file = path
    return key


@pytest.fixture
async def engine():
    """Connexion à auth_test_db, avec des tables vides à chaque test."""
    engine = create_async_engine(settings.database_url.set(database="auth_test_db"))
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
async def client(engine):
    """Client HTTP branché sur l'application, avec la base de test."""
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
