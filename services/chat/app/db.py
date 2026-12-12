from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings

# Aucune connexion ici : elle est ouverte à la première requête.
engine = create_async_engine(settings.database_url)
session_factory = async_sessionmaker(engine, expire_on_commit=False)


async def get_db():
    """Une session de base par requête, fermée à la fin de la requête."""
    async with session_factory() as session:
        yield session


Db = Annotated[AsyncSession, Depends(get_db)]
