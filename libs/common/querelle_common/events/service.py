"""Branchement de la publication d'événements dans un service FastAPI (chat).

Dans le service :

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        async with publisher_lifespan(app, settings.redis_url):
            yield

    app = FastAPI(lifespan=lifespan)

    @router.post(...)
    async def create_message(..., publisher: Publisher):
        ...  # écriture en base + commit
        await publisher.publish(server_topic(server_id), Event(...))

Même principe que querelle_common.auth : l'objet partagé vit dans app.state,
une dépendance FastAPI le donne aux routes.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from redis.asyncio import Redis
from redis.exceptions import RedisError

from .connection import create_redis
from .publisher import EventPublisher


@asynccontextmanager
async def publisher_lifespan(app: FastAPI, redis_url: str) -> AsyncIterator[None]:
    """Crée le client Redis et l'EventPublisher au démarrage, ferme le client à l'arrêt.

    Aucune connexion n'est tentée ici : chat démarre même si Redis est absent
    (la publication est « au mieux », ADR-0006).
    """
    client = create_redis(redis_url)
    app.state.redis = client
    app.state.event_publisher = EventPublisher(client)
    try:
        yield
    finally:
        await client.aclose()


def get_publisher(request: Request) -> EventPublisher:
    """Dépendance FastAPI. Le service doit utiliser publisher_lifespan."""
    return request.app.state.event_publisher


Publisher = Annotated[EventPublisher, Depends(get_publisher)]


async def redis_ping(redis: Redis) -> bool:
    """True si Redis répond, pour l'afficher dans /health. Ne lève jamais."""
    try:
        return bool(await redis.ping())
    except (RedisError, OSError):
        return False
