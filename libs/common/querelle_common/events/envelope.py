"""Enveloppe commune à tous les événements publiés sur Redis (ADR-0006).

Format sur le fil : {"type", "version", "id", "occurred_at", "data", "request_id"}.
Ce module ne connaît aucun type d'événement métier : "message.created",
"member.removed"... sont définis par le service chat, qui les publie
(docs/api/chat.md, section « Événements publiés »).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, ValidationError, field_validator

from ..logs import request_id_var


class InvalidEvent(ValueError):
    """Le texte reçu n'est pas un événement valide (JSON cassé ou champ manquant)."""


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


class Event(BaseModel):
    type: str = Field(min_length=1)  # ex. "message.created"
    version: int = 1  # version du format de `data` pour ce type
    id: UUID = Field(default_factory=uuid4)  # identifiant unique de l'événement
    occurred_at: datetime = Field(default_factory=_now_utc)  # toujours en UTC
    data: dict[str, Any] = Field(default_factory=dict)  # contenu métier
    # Requête qui a produit l'événement : suivie dans les logs de realtime.
    request_id: str | None = Field(default_factory=request_id_var.get)

    @field_validator("occurred_at")
    @classmethod
    def _en_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("occurred_at doit préciser son fuseau horaire")
        return value.astimezone(timezone.utc)

    def to_json(self) -> str:
        return self.model_dump_json()

    @classmethod
    def from_json(cls, raw: str | bytes) -> Event:
        try:
            return cls.model_validate_json(raw)
        except ValidationError as exc:
            raise InvalidEvent(str(exc)) from exc