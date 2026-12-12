"""Branchement de l'abonnement aux événements dans un service FastAPI (realtime).

Dans le service :

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        async with subscriber_lifespan(
            app, settings.redis_url, relay_event, close_all_websockets
        ):
            yield

    app = FastAPI(lifespan=lifespan)

    @app.websocket("/ws")
    async def ws(websocket: WebSocket, subscriber: Subscriber):
        ...
        await subscriber.subscribe(server_topic(server_id))  # puis vérif. membre

- relay_event(topic, event) : transmet l'événement aux WebSockets abonnés ;
- close_all_websockets() : ferme les WebSockets avec le code 4003 (Redis perdu).

Même principe que querelle_common.auth : l'objet partagé vit dans app.state,
une dépendance FastAPI le donne aux routes (HTTP et WebSocket).
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI
from starlette.requests import HTTPConnection

from .connection import create_subscriber_redis
from .subscriber import ConnectionLostHandler, EventHandler, EventSubscriber

logger = logging.getLogger(__name__)


def _log_crash(task: asyncio.Task[None]) -> None:
    # run() ne s'arrête que par annulation : toute autre fin est un bug à voir.
    if not task.cancelled() and task.exception() is not None:
        logger.error("redis_subscriber_crashed", exc_info=task.exception())


@asynccontextmanager
async def subscriber_lifespan(
    app: FastAPI,
    redis_url: str,
    handler: EventHandler,
    on_connection_lost: ConnectionLostHandler,
) -> AsyncIterator[None]:
    """Crée l'EventSubscriber et lance sa boucle run() pendant toute la vie du service.

    Aucune connexion n'est ouverte ici : elle l'est au premier subscribe.
    À l'arrêt, la boucle est annulée et la connexion fermée.
    """
    client = create_subscriber_redis(redis_url)
    subscriber = EventSubscriber(client)
    app.state.event_subscriber = subscriber
    task = asyncio.create_task(
        subscriber.run(handler, on_connection_lost), name="redis-subscriber"
    )
    task.add_done_callback(_log_crash)
    try:
        yield
    finally:
        task.cancel()
        # return_exceptions : un plantage déjà journalisé ne bloque pas l'arrêt.
        await asyncio.gather(task, return_exceptions=True)
        await subscriber.aclose()
        await client.aclose()


def get_subscriber(connection: HTTPConnection) -> EventSubscriber:
    """Dépendance FastAPI, utilisable dans une route HTTP comme WebSocket.

    Le service doit utiliser subscriber_lifespan.
    """
    return connection.app.state.event_subscriber


Subscriber = Annotated[EventSubscriber, Depends(get_subscriber)]
