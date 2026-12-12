"""Création du client Redis asynchrone partagé par les services."""

from __future__ import annotations

from redis.asyncio import Redis
from redis.asyncio.retry import Retry
from redis.backoff import NoBackoff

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
    Pour un abonné (EventSubscriber), utiliser create_subscriber_redis.
    """
    return Redis.from_url(
        url,
        decode_responses=True,
        socket_timeout=socket_timeout,
        socket_connect_timeout=socket_connect_timeout,
        health_check_interval=30,
    )


def create_subscriber_redis(url: str) -> Redis:
    """Client Redis réservé à un EventSubscriber.

    - socket_timeout=None : la connexion reste ouverte en attendant les messages ;
    - aucune nouvelle tentative (retries=0) : sinon redis-py se reconnecterait
      en silence et des événements seraient perdus sans que personne le sache.
      Une coupure doit remonter pour que realtime ferme les WebSockets (4003) ;
    - pas de health check redis-py : EventSubscriber envoie ses propres PING
      (celui de redis-py lirait la réponse en même temps que la boucle de réception).
    """
    return Redis.from_url(
        url,
        decode_responses=True,
        socket_timeout=None,
        socket_connect_timeout=DEFAULT_CONNECT_TIMEOUT,
        health_check_interval=0,
        retry=Retry(NoBackoff(), retries=0),
    )
