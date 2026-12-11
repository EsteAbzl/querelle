from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config import settings

engine = create_async_engine(settings.database_url)
# expire_on_commit=False : les objets restent lisibles après commit (pas de rechargement implicite en async).
session_factory = async_sessionmaker(engine, expire_on_commit=False)


async def get_db():
    """Une session de base par requête, fermée à la fin de la requête."""
    async with session_factory() as session:
        yield session
