"""Seul point d'accès aux appartenances pour le reste de chat (ADR-0012).

Le module messages, et la route interne appelée par realtime, passent par get_role :
ils ne lisent jamais la table memberships eux-mêmes.
"""

from enum import StrEnum
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Channel, Membership


class Role(StrEnum):
    ADMIN = "admin"
    USER = "user"


class NotMember(HTTPException):
    """Pas membre du serveur, ou serveur inexistant : 403 dans les deux cas."""

    def __init__(self):
        super().__init__(403, "Pas membre de ce serveur")


class ChannelNotFound(HTTPException):
    """Le channel n'existe pas, ou n'est pas dans ce serveur."""

    def __init__(self):
        super().__init__(404, "Channel introuvable")


class NotAdmin(HTTPException):
    """Action réservée à l'admin du serveur."""

    def __init__(self):
        super().__init__(403, "Réservé à l'admin du serveur")


async def get_role(
    db: AsyncSession, server_id: UUID, user_id: UUID, channel_id: UUID | None = None
) -> Role:
    """Rôle de l'utilisateur dans le serveur.

    Avec channel_id, vérifie aussi que le channel est dans ce serveur. À appeler avec
    la session de l'opération : la vérification fait partie de la même transaction.
    """
    role = await db.scalar(
        select(Membership.role).where(
            Membership.server_id == server_id, Membership.user_id == user_id
        )
    )
    # L'appartenance d'abord : un non-membre n'apprend rien sur les channels.
    if role is None:
        raise NotMember()
    if channel_id is not None:
        channel = await db.scalar(
            select(Channel.id).where(
                Channel.id == channel_id, Channel.server_id == server_id
            )
        )
        if channel is None:
            raise ChannelNotFound()
    return Role(role)
