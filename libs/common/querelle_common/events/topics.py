"""Noms des topics Redis Pub/Sub (ADR-0006, ADR-0010, ADR-0012).

Un seul type de topic : `server:{server_id}`. Il transporte les messages, les
channels, les membres et les révocations (member.removed, server.deleted), qui
arrivent ainsi dans l'ordre de publication. Défini à un seul endroit pour que
l'émetteur (chat) et les abonnés (realtime) ne divergent pas.
"""

from __future__ import annotations

from uuid import UUID

_SERVER_PREFIX = "server:"


def server_topic(server_id: UUID | str) -> str:
    """Topic de tous les événements d'un serveur."""
    server_id = str(server_id)
    if not server_id:
        raise ValueError("server_id vide")
    return f"{_SERVER_PREFIX}{server_id}"


def server_id_from_topic(topic: str) -> str | None:
    """Inverse de server_topic : renvoie le server_id, ou None si ce n'est pas un topic serveur."""
    if topic.startswith(_SERVER_PREFIX) and len(topic) > len(_SERVER_PREFIX):
        return topic[len(_SERVER_PREFIX):]
    return None
