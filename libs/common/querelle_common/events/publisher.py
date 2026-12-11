"""Publication d'événements sur Redis Pub/Sub (ADR-0006).

À appeler APRÈS le commit en base : on ne diffuse jamais ce qui n'est pas enregistré.
La publication est « au mieux » : un échec est journalisé et ne remonte jamais,
pour ne pas faire échouer la requête HTTP (la base reste la source de vérité,
les clients rattrapent par l'historique REST).
"""

from __future__ import annotations

import logging

from redis.asyncio import Redis
from redis.exceptions import RedisError

from .envelope import Event

logger = logging.getLogger(__name__)


def _event_fields(topic: str, event: Event) -> dict[str, str]:
    # Champs ajoutés au log JSON (format de querelle_common.logs : extra={"fields": {...}}).
    return {"topic": topic, "event_type": event.type, "event_id": str(event.id)}


class EventPublisher:
    def __init__(self, redis: Redis) -> None:
        # Le client appartient à l'appelant (créé et fermé dans le lifespan du service).
        self._redis = redis

    async def publish(self, topic: str, event: Event) -> bool:
        """Publie `event` sur `topic`. Renvoie False si Redis n'a pas pu être joint."""
        try:
            receivers = await self._redis.publish(topic, event.to_json())
        except (RedisError, OSError) as exc:
            logger.warning(
                "event_publish_failed",
                extra={"fields": {**_event_fields(topic, event), "error": repr(exc)}},
            )
            return False
        logger.debug(
            "event_published",
            extra={"fields": {**_event_fields(topic, event), "receivers": receivers}},
        )
        return True
