"""Création du client Redis asynchrone partagé par les services."""

from __future__ import annotations

from redis.asyncio import Redis

# Timeouts courts : un Redis en panne ne doit jamais bloquer une requête HTTP,
# la publication est « au mieux » (ADR-0006).
DEFAULT_SOCKET_TIMEOUT = 0.5  # secondes
DEFAULT_CONNECT_TIMEOUT = 0.5  # secondes


def create_redis(
    url: str,
    *,
    socket_timeout: float | None = DEFAULT_SOCKET_TIMEOUT,
    socket_connect_timeout: float = DEFAULT_CONNECT_TIMEOUT,
) -> Redis:
    """Client Redis (ex. url = "redis://redis:6379/0").

    Les réponses sont décodées en str (les événements sont du JSON UTF-8).
    La connexion est ouverte à la première commande, pas ici.
    Pour un abonné (connexion longue), passer socket_timeout=None.
    """
    return Redis.from_url(
        url,
        decode_responses=True,
        socket_timeout=socket_timeout,
        socket_connect_timeout=socket_connect_timeout,
        health_check_interval=30,
    )
