"""Qui écoute quel serveur, dans cette instance de realtime.

Redis ne connaît que l'instance : un seul abonnement au topic server:{id},
quel que soit le nombre de WebSockets intéressées. Le hub garde le détail :
- pour chaque serveur, les connexions abonnées (qui reçoivent ses événements) ;
- combien de connexions ont besoin du topic, abonnements en cours compris.
  Quand ce nombre retombe à 0, l'instance se désabonne de Redis.
"""

import json
import logging
from collections import Counter
from typing import Any, Protocol
from uuid import UUID

from querelle_common.events import (
    Event,
    EventSubscriber,
    SubscribeFailed,
    server_id_from_topic,
    server_topic,
)

from app.membership import Membership, MembershipClient
from app.protocol import CloseCode, error, event_message, subscribed, unsubscribed
from app.tokens import AuthenticatedUser

logger = logging.getLogger(__name__)


class Client(Protocol):
    """Ce que le hub utilise d'une connexion (ClientConnection)."""

    user: AuthenticatedUser | None

    def send_json(self, message: dict[str, Any]) -> None: ...
    def send_text(self, raw: str) -> None: ...
    def stop(self, code: CloseCode) -> None: ...


class Hub:
    def __init__(
        self, subscriber: EventSubscriber, membership: MembershipClient
    ) -> None:
        self._subscriber = subscriber
        self._membership = membership
        self._clients: set[Client] = set()  # toutes les connexions authentifiées
        self._listeners: dict[UUID, set[Client]] = {}  # abonnés de chaque serveur
        self._needed: Counter[UUID] = Counter()  # abonnés + abonnements en cours

    def connect(self, client: Client) -> None:
        self._clients.add(client)

    async def leave(self, client: Client) -> None:
        """La connexion se ferme : elle quitte tous ses serveurs."""
        self._clients.discard(client)
        for server_id, listeners in list(self._listeners.items()):
            if client in listeners:
                await self._remove(client, server_id)

    async def subscribe(self, client: Client, server_id: UUID) -> None:
        """Abonne le client aux événements du serveur, s'il en est membre.

        Ordre imposé par l'ADR-0010 : d'abord l'abonnement Redis (confirmé),
        puis la question à chat. Répond subscribed, ou error forbidden/unavailable.
        """
        assert client.user is not None
        if client in self._listeners.get(server_id, ()):
            client.send_json(subscribed(server_id))  # déjà abonné
            return
        self._needed[server_id] += 1
        added = False
        try:
            try:
                await self._subscriber.subscribe(server_topic(server_id))
            except SubscribeFailed:
                client.send_json(error("unavailable", server_id))
                return
            answer = await self._membership.check(server_id, client.user.user_id)
            if answer is Membership.NOT_MEMBER:
                client.send_json(error("forbidden", server_id))
                return
            if answer is Membership.UNAVAILABLE:
                client.send_json(error("unavailable", server_id))
                return
            # Pas d'attente entre l'ajout et la réponse : subscribed part
            # avant le premier événement relayé à ce client.
            self._listeners.setdefault(server_id, set()).add(client)
            added = True
            client.send_json(subscribed(server_id))
        finally:
            if not added:
                await self._release(server_id)

    async def unsubscribe(self, client: Client, server_id: UUID) -> None:
        if client in self._listeners.get(server_id, ()):
            await self._remove(client, server_id)
        # Répond même s'il n'était pas abonné : le client voulait ce résultat.
        client.send_json(unsubscribed(server_id, "requested"))

    async def relay(self, topic: str, event: Event) -> None:
        """Handler de l'EventSubscriber : transmet l'événement aux abonnés.

        Rapide : le message est déposé dans la file de chaque connexion.
        """
        server_id = _parse_server_id(topic)
        if server_id is None:
            return
        listeners = self._listeners.get(server_id)
        if not listeners:
            return
        raw = json.dumps(event_message(event))  # sérialisé une seule fois
        for client in list(listeners):
            client.send_text(raw)

    async def redis_lost(self) -> None:
        """Redis coupé : tous les abonnements sont perdus (ADR-0006).

        Les clients se reconnectent, se réabonnent et rattrapent l'historique.
        """
        logger.warning(
            "ws_closing_all_redis_lost", extra={"fields": {"count": len(self._clients)}}
        )
        for client in list(self._clients):
            client.stop(CloseCode.REDIS_LOST)

    async def _remove(self, client: Client, server_id: UUID) -> None:
        listeners = self._listeners[server_id]
        listeners.discard(client)
        if not listeners:
            del self._listeners[server_id]
        await self._release(server_id)

    async def _release(self, server_id: UUID) -> None:
        self._needed[server_id] -= 1
        if self._needed[server_id] <= 0:
            del self._needed[server_id]
            # Plus personne ici n'écoute ce serveur : on libère le topic Redis.
            await self._subscriber.unsubscribe(server_topic(server_id))


def _parse_server_id(topic: str) -> UUID | None:
    raw = server_id_from_topic(topic)
    try:
        return UUID(raw) if raw else None
    except ValueError:
        return None
