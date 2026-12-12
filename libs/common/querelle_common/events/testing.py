"""Outils de test pour les services qui publient des événements (chat).

    recorder = RecordingPublisher()
    app.dependency_overrides[get_publisher] = lambda: recorder
    ...  # appel de la route
    assert recorder.types() == ["message.created"]

Pas besoin de Redis : les événements sont gardés en mémoire.
"""

from __future__ import annotations

from .envelope import Event
from .publisher import EventPublisher


class RecordingPublisher(EventPublisher):
    """Faux EventPublisher qui enregistre ce qu'on lui demande de publier.

    fail=True simule un Redis en panne : publish renvoie False, comme le vrai.
    """

    def __init__(self, *, fail: bool = False) -> None:
        # Pas d'appel à super().__init__ : aucun client Redis.
        self.fail = fail
        self.published: list[tuple[str, Event]] = []

    async def publish(self, topic: str, event: Event) -> bool:
        if self.fail:
            return False
        self.published.append((topic, event))
        return True

    def types(self) -> list[str]:
        """Les types publiés, dans l'ordre (ex. ["message.created"])."""
        return [event.type for _, event in self.published]
