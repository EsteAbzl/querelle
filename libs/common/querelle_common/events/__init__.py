"""Bus d'événements Redis Pub/Sub partagé par les services (ADR-0006).

Technique uniquement : aucun type d'événement métier ici.
"""

from .connection import create_redis, create_subscriber_redis
from .envelope import Event, InvalidEvent
from .publisher import EventPublisher
from .subscriber import EventSubscriber, SubscribeFailed
from .topics import server_id_from_topic, server_topic

__all__ = [
    "Event",
    "EventPublisher",
    "EventSubscriber",
    "InvalidEvent",
    "SubscribeFailed",
    "create_redis",
    "create_subscriber_redis",
    "server_id_from_topic",
    "server_topic",
]
