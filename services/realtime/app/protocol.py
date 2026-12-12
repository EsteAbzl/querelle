"""Protocole de la WebSocket /ws (docs/api/realtime.md).

Le client n'envoie que des messages de contrôle : auth, subscribe, unsubscribe.
"""

from enum import IntEnum
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, TypeAdapter, ValidationError
from querelle_common.events import Event


class CloseCode(IntEnum):
    # Pas d'auth valide dans les délais, token invalide ou message avant auth.
    AUTH_REQUIRED = 4001
    TOKEN_EXPIRED = 4002  # token expiré sans renouvellement
    REDIS_LOST = 4003  # connexion à Redis perdue (ADR-0006)
    USER_CHANGED = 4004  # token renvoyé pour un autre utilisateur
    # Standard WebSocket « réessayer plus tard » : auth n'a encore jamais donné
    # ses clés publiques (token invérifiable), ou le client ne lit pas assez vite
    # les événements qu'on lui envoie. Le front se reconnecte plus tard.
    TRY_AGAIN_LATER = 1013


class Auth(BaseModel):
    op: Literal["auth"]
    token: str = Field(min_length=1)


class Subscribe(BaseModel):
    op: Literal["subscribe"]
    server_id: UUID


class Unsubscribe(BaseModel):
    op: Literal["unsubscribe"]
    server_id: UUID


ClientMessage = Auth | Subscribe | Unsubscribe

# Le champ "op" choisit le modèle : un op inconnu est une erreur de validation.
_client_message = TypeAdapter(Annotated[ClientMessage, Field(discriminator="op")])


class BadMessage(ValueError):
    """Message illisible : pas du JSON, op inconnu ou champ manquant."""


def parse_client_message(raw: str) -> ClientMessage:
    try:
        return _client_message.validate_json(raw)
    except ValidationError as error:
        raise BadMessage(str(error)) from error


def error(code: str, server_id: UUID | None = None) -> dict[str, Any]:
    """Erreur sur une requête du client : la connexion reste ouverte."""
    return {
        "op": "error",
        "code": code,
        "server_id": str(server_id) if server_id else None,
    }


def subscribed(server_id: UUID) -> dict[str, Any]:
    return {"op": "subscribed", "server_id": str(server_id)}


def unsubscribed(
    server_id: UUID, reason: Literal["requested", "removed"]
) -> dict[str, Any]:
    return {"op": "unsubscribed", "server_id": str(server_id), "reason": reason}


def event_message(event: Event) -> dict[str, Any]:
    """Événement Redis transmis au client : seulement type et data."""
    return {"op": "event", "type": event.type, "data": event.data}
