"""Routes appelées par les autres services, jamais par le navigateur.

Traefik ne publie que /api/... (ADR-0009) : /internal/... n'est joignable que depuis
le réseau Docker.
"""

from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel

from app.db import Db
from app.membership import Role, get_role

router = APIRouter(prefix="/internal")


class MemberRole(BaseModel):
    role: Role


@router.get("/servers/{server_id}/members/{user_id}")
async def member_role(
    server_id: UUID, user_id: UUID, db: Db, channel_id: UUID | None = None
) -> MemberRole:
    """Appartenance et rôle, pour le subscribe de realtime (ADR-0010).

    403 si l'utilisateur n'est pas membre ; avec channel_id, 404 si le channel
    n'est pas dans ce serveur.
    """
    return MemberRole(role=await get_role(db, server_id, user_id, channel_id))
