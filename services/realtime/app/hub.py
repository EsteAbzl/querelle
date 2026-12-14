"""Qui écoute quel serveur, dans cette instance de realtime.

Redis ne connaît que l'instance : un seul abonnement au topic server:{id},
quel que soit le nombre de WebSockets intéressées. Le hub garde le détail :
- pour chaque serveur, les connexions abonnées (qui reçoivent ses événements) ;
- combien de connexions ont besoin du topic, abonnements en cours compris.
  Quand ce nombre retombe à 0, l'instance se désabonne de Redis.

Révocations (ADR-0010) : member.removed et server.deleted désabonnent aussitôt
les connexions concernées, y compris un subscribe en cours de vérification.
À chaque renouvellement du token, l'appartenance de chaque abonnement est
revérifiée : filet de sécurité si un de ces événements a été perdu.
"""

import asyncio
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
        # Subscribe en attente de la réponse de chat -> True s'il a été révoqué
        # entre-temps (member.removed ou server.deleted reçu pendant la question).
        self._checking: dict[tuple[UUID, Client], bool] = {}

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
            # Redis confirmé : une révocation publiée à partir d'ici nous parviendra.
            self._checking[server_id, client] = False
            try:
                answer = await self._membership.check(server_id, client.user.user_id)
            finally:
                revoked = self._checking.pop((server_id, client))
            if revoked or answer is Membership.NOT_MEMBER:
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

    async def recheck(self, client: Client) -> None:
        """Token renouvelé : revérifie auprès de chat chaque abonnement du client.

        Désabonne (removed) des serveurs dont il n'est plus membre. Si chat ne
        répond pas, l'abonnement est gardé (ADR-0010).
        """
        assert client.user is not None
        user_id = client.user.user_id
        server_ids = [sid for sid, ls in self._listeners.items() if client in ls]
        # Toutes les questions partent en même temps.
        answers = await asyncio.gather(
            *(self._membership.check(sid, user_id) for sid in server_ids)
        )
        for server_id, answer in zip(server_ids, answers, strict=True):
            if answer is Membership.NOT_MEMBER:
                await self._revoke(client, server_id, cause="recheck")

    async def relay(self, topic: str, event: Event) -> None:
        """Handler de l'EventSubscriber : transmet l'événement aux abonnés.

        Rapide : le message est déposé dans la file de chaque connexion.
        """
        server_id = _parse_server_id(topic)
        if server_id is None:
            return
        if event.type == "server.deleted":
            await self._server_deleted(server_id)
            return  # pas de relais : chaque abonné reçoit unsubscribed
        if event.type == "member.removed":
            # D'abord désabonner le membre retiré, puis prévenir les autres.
            await self._member_removed(server_id, event.data.get("user_id"))
        listeners = self._listeners.get(server_id, set())
        logger.info(
            "event_relayed",
            extra={
                "fields": {
                    "topic": topic,
                    "event_type": event.type,
                    "event_id": str(event.id),
                    "recipients": len(listeners),
                }
            },
        )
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

    async def _member_removed(self, server_id: UUID, user_id: object) -> None:
        def is_removed(client: Client) -> bool:
            return client.user is not None and str(client.user.user_id) == user_id

        for key in self._checking:
            if key[0] == server_id and is_removed(key[1]):
                self._checking[key] = True
        for client in list(self._listeners.get(server_id, ())):
            if is_removed(client):
                await self._revoke(client, server_id, cause="member.removed")

    async def _server_deleted(self, server_id: UUID) -> None:
        for key in self._checking:
            if key[0] == server_id:
                self._checking[key] = True
        for client in list(self._listeners.get(server_id, ())):
            await self._revoke(client, server_id, cause="server.deleted")

    async def _revoke(self, client: Client, server_id: UUID, *, cause: str) -> None:
        """Le client n'a plus le droit d'écouter ce serveur."""
        if client not in self._listeners.get(server_id, ()):
            return  # déjà parti entre-temps
        client.send_json(unsubscribed(server_id, "removed"))
        user_id = str(client.user.user_id) if client.user else None
        logger.info(
            "ws_unsubscribed_removed",
            extra={
                "fields": {
                    "server_id": str(server_id),
                    "user_id": user_id,
                    "cause": cause,
                }
            },
        )
        await self._remove(client, server_id)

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
