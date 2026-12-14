"""Réception des événements Redis Pub/Sub (ADR-0006), utilisée par realtime.

Une seule connexion Redis par instance realtime, quel que soit le nombre de clients :
- subscribe(topic) ne rend la main qu'une fois l'abonnement CONFIRMÉ par Redis.
  realtime vérifie l'appartenance au serveur seulement après (ADR-0010) : une
  révocation publiée pendant cette vérification est donc forcément reçue ;
- run() est la seule boucle qui lit la connexion. Elle confirme les abonnements,
  décode les enveloppes et appelle le handler de realtime ;
- une coupure de Redis appelle on_connection_lost (realtime ferme alors les
  WebSockets avec le code 4003), puis l'abonné repart de zéro : les clients se
  reconnectent et se réabonnent.

Le client Redis doit venir de create_subscriber_redis (pas de reconnexion silencieuse).
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from redis.asyncio import Redis
from redis.exceptions import ConnectionError as RedisConnectionError
from redis.exceptions import RedisError

from ..logs import request_id_var
from .envelope import Event, InvalidEvent

logger = logging.getLogger(__name__)

EventHandler = Callable[[str, Event], Awaitable[None]]  # (topic, événement)
ConnectionLostHandler = Callable[[], Awaitable[None]]

DEFAULT_CONFIRM_TIMEOUT = 2.0  # secondes pour que Redis confirme un abonnement
DEFAULT_PING_INTERVAL = 10.0  # secondes entre deux PING quand rien n'arrive
_READ_TIMEOUT = 1.0  # la boucle se réveille au moins une fois par seconde


class SubscribeFailed(Exception):
    """Redis n'a pas confirmé l'abonnement (injoignable, coupure ou délai dépassé)."""


class EventSubscriber:
    def __init__(
        self,
        redis: Redis,
        *,
        confirm_timeout: float = DEFAULT_CONFIRM_TIMEOUT,
        ping_interval: float = DEFAULT_PING_INTERVAL,
    ) -> None:
        # Le client appartient à l'appelant (créé et fermé dans le lifespan du service).
        self._redis = redis
        self._confirm_timeout = confirm_timeout
        self._ping_interval = ping_interval
        self._pubsub = redis.pubsub()
        self._topics: set[str] = set()  # abonnements confirmés par Redis
        # En attente de confirmation : le future vaut True (confirmé) ou False (échec).
        self._pending: dict[str, asyncio.Future[bool]] = {}
        self._connected = asyncio.Event()  # une connexion existe : run() peut lire
        # Erreur vue en écrivant (subscribe/unsubscribe), traitée par run().
        self._broken: Exception | None = None

    @property
    def topics(self) -> frozenset[str]:
        return frozenset(self._topics)

    async def subscribe(self, topic: str) -> None:
        """S'abonne à `topic` et attend la confirmation de Redis.

        Lève SubscribeFailed si Redis ne confirme pas. run() doit tourner,
        sinon personne ne lit la confirmation et le délai expire.
        Plusieurs appels pour le même topic partagent le même abonnement.
        """
        if topic in self._topics:
            return
        waiter = self._pending.get(topic)
        if waiter is None:
            waiter = asyncio.get_running_loop().create_future()
            self._pending[topic] = waiter
            try:
                await self._pubsub.subscribe(topic)
            except (RedisError, OSError) as exc:
                self._fail(topic, waiter)
                self._mark_broken(exc)
                raise SubscribeFailed(topic) from exc
            self._connected.set()

        try:
            # shield : si cet appelant est annulé, les autres attendent toujours.
            async with asyncio.timeout(self._confirm_timeout):
                confirmed = await asyncio.shield(waiter)
        except TimeoutError as exc:
            self._fail(topic, waiter)
            # La confirmation arrivera peut-être plus tard : on annule l'abonnement.
            await self._unsubscribe_quietly(topic)
            raise SubscribeFailed(topic) from exc
        if not confirmed:  # connexion perdue pendant l'attente
            raise SubscribeFailed(topic)

    async def unsubscribe(self, topic: str) -> None:
        """Se désabonne de `topic`. Les messages encore en route sont ignorés."""
        if topic not in self._topics:
            return
        self._topics.discard(topic)
        await self._unsubscribe_quietly(topic)

    async def run(
        self, handler: EventHandler, on_connection_lost: ConnectionLostHandler
    ) -> None:
        """Boucle de réception, à lancer dans une tâche pour toute la vie du service.

        Ne se termine que si la tâche est annulée. Le handler doit être rapide
        (par ex. déposer l'événement dans la file de chaque WebSocket).
        """
        while True:
            await self._connected.wait()
            if self._pubsub.connection is None:  # remis à zéro pendant un subscribe
                self._connected.clear()
                continue
            try:
                await self._receive(handler)
            except (RedisError, OSError) as exc:
                logger.warning(
                    "redis_subscriber_connection_lost",
                    extra={
                        "fields": {"topics": sorted(self._topics), "error": repr(exc)}
                    },
                )
                await self._reset()
                try:
                    await on_connection_lost()
                except Exception:
                    logger.exception("redis_connection_lost_handler_failed")

    async def aclose(self) -> None:
        """Ferme la connexion d'abonnement. Annuler la tâche run() avant."""
        await self._reset()

    async def _receive(self, handler: EventHandler) -> None:
        loop = asyncio.get_running_loop()
        last_seen = loop.time()
        next_ping = last_seen + self._ping_interval
        while True:
            if self._broken is not None:
                raise self._broken
            message = await self._pubsub.get_message(timeout=_READ_TIMEOUT)
            now = loop.time()
            if message is not None:
                last_seen = now
                await self._dispatch(message, handler)
            if now >= next_ping:
                # La réponse (pong) est lue par cette boucle comme un message.
                await self._pubsub.ping()
                next_ping = now + self._ping_interval
            if now - last_seen > 3 * self._ping_interval:
                raise RedisConnectionError("Redis ne répond plus aux PING")

    async def _dispatch(self, message: dict[str, Any], handler: EventHandler) -> None:
        kind = message["type"]
        topic = message["channel"]
        if kind == "subscribe":
            waiter = self._pending.pop(topic, None)
            if waiter is not None and not waiter.done():
                self._topics.add(topic)
                waiter.set_result(True)
        elif kind == "message" and topic in self._topics:
            await self._deliver(topic, message["data"], handler)
        # "unsubscribe", "pong" et les messages d'un topic quitté sont ignorés.

    async def _deliver(self, topic: str, raw: str, handler: EventHandler) -> None:
        try:
            event = Event.from_json(raw)
        except InvalidEvent as exc:
            logger.warning(
                "event_invalid", extra={"fields": {"topic": topic, "error": str(exc)}}
            )
            return
        token = request_id_var.set(event.request_id)
        try:
            await handler(topic, event)
        except Exception:
            # Un bug du handler ne doit pas couper la réception des autres événements.
            logger.exception(
                "event_handler_failed",
                extra={
                    "fields": {
                        "topic": topic,
                        "event_type": event.type,
                        "event_id": str(event.id),
                    }
                },
            )
        finally:
            request_id_var.reset(token)

    async def _unsubscribe_quietly(self, topic: str) -> None:
        try:
            await self._pubsub.unsubscribe(topic)
        except (RedisError, OSError) as exc:
            self._mark_broken(exc)

    def _mark_broken(self, exc: Exception) -> None:
        # Seulement si run() lit une connexion : elle la jettera et préviendra realtime.
        # Sans connexion ouverte, il n'y a rien à jeter.
        if self._connected.is_set():
            self._broken = exc

    def _fail(self, topic: str, waiter: asyncio.Future[bool]) -> None:
        # Un résultat plutôt qu'une exception : asyncio.shield journaliserait
        # une exception que plus personne n'attend.
        if self._pending.get(topic) is waiter:
            del self._pending[topic]
        if not waiter.done():
            waiter.set_result(False)

    async def _reset(self) -> None:
        # Repart de zéro : aucun abonnement, nouvelle connexion au prochain subscribe.
        self._connected.clear()
        self._broken = None
        self._topics.clear()
        for topic, waiter in list(self._pending.items()):
            self._fail(topic, waiter)
        old, self._pubsub = self._pubsub, self._redis.pubsub()
        try:
            await old.aclose()
        except (RedisError, OSError):
            pass  # la connexion est déjà morte
