"""Bus d'événements Redis Pub/Sub partagé par les services (ADR-0006).

Technique uniquement : aucun type d'événement métier ici.
"""

from .envelope import Event, InvalidEvent

__all__ = ["Event", "InvalidEvent"]