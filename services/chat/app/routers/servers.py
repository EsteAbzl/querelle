"""Serveurs et membres (docs/api/chat.md)."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, StringConstraints
from querelle_common.auth import CurrentUser, Principal
from querelle_common.events import Event, server_topic
from querelle_common.events.service import Publisher
from sqlalchemy import delete, select, update

from app.db import Db
from app.membership import NotAdmin, Role, get_role
from app.models import Channel, Membership, Server

router = APIRouter(prefix="/servers")

ServerName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)
]


class NewServer(BaseModel):
    name: ServerName


class ServerOut(BaseModel):
    id: UUID
    name: str
    role: Role  # le rôle de l'utilisateur connecté dans ce serveur
    created_at: datetime


class MemberOut(BaseModel):
    user_id: UUID
    username: str
    role: Role
    joined_at: datetime


def require_username(user: Principal) -> None:
    """Le pseudo est copié dans l'appartenance : il doit déjà être choisi."""
    if not user.username:
        raise HTTPException(403, "Choisis d'abord un pseudo")


@router.post("", status_code=201)
async def create_server(body: NewServer, user: CurrentUser, db: Db) -> ServerOut:
    """Le créateur devient l'unique admin ; un channel general est créé avec le serveur."""
    require_username(user)
    server = Server(name=body.name)
    db.add(server)
    await db.flush()  # pour connaître server.id
    db.add_all(
        [
            Membership(
                server_id=server.id,
                user_id=user.user_id,
                username=user.username,
                role=Role.ADMIN,
            ),
            Channel(server_id=server.id, name="general"),
        ]
    )
    await db.commit()
    await db.refresh(server)
    # Pas d'événement : personne d'autre n'est encore abonné à ce serveur.
    return ServerOut(
        id=server.id, name=server.name, role=Role.ADMIN, created_at=server.created_at
    )


@router.get("")
async def my_servers(user: CurrentUser, db: Db) -> list[ServerOut]:
    """Les serveurs de l'utilisateur, du plus ancien rejoint au plus récent."""
    if user.username:
        # Met à jour le pseudo copié s'il a changé depuis (ADR-0007).
        await db.execute(
            update(Membership)
            .where(
                Membership.user_id == user.user_id, Membership.username != user.username
            )
            .values(username=user.username)
        )
        await db.commit()
    rows = await db.execute(
        select(Server, Membership.role)
        .join(Membership, Membership.server_id == Server.id)
        .where(Membership.user_id == user.user_id)
        .order_by(Membership.joined_at, Server.id)
    )
    return [
        ServerOut(
            id=server.id, name=server.name, role=role, created_at=server.created_at
        )
        for server, role in rows
    ]


@router.get("/{server_id}/members")
async def members(server_id: UUID, user: CurrentUser, db: Db) -> list[MemberOut]:
    """Les membres du serveur, pour ses membres seulement."""
    await get_role(db, server_id, user.user_id)
    rows = await db.scalars(
        select(Membership)
        .where(Membership.server_id == server_id)
        # L'admin d'abord ("admin" < "user"), puis par ordre d'arrivée.
        .order_by(Membership.role, Membership.joined_at, Membership.user_id)
    )
    return [
        MemberOut(
            user_id=m.user_id, username=m.username, role=m.role, joined_at=m.joined_at
        )
        for m in rows
    ]


@router.delete("/{server_id}/members/me", status_code=204)
async def leave(
    server_id: UUID, user: CurrentUser, db: Db, publisher: Publisher
) -> Response:
    """Quitter le serveur (SRV-04). Si c'est l'admin, le serveur est supprimé."""
    role = await get_role(db, server_id, user.user_id)
    if role == Role.ADMIN:
        # La base supprime en cascade appartenances, invitations, channels et messages.
        await db.execute(delete(Server).where(Server.id == server_id))
        await db.commit()
        event = Event(type="server.deleted", data={"server_id": str(server_id)})
    else:
        await remove_member(db, server_id, user.user_id)
        event = member_removed(server_id, user.user_id)
    # Après le commit : on ne diffuse que ce qui est enregistré (ADR-0006).
    await publisher.publish(server_topic(server_id), event)
    return Response(status_code=204)


@router.delete("/{server_id}/members/{user_id}", status_code=204)
async def kick(
    server_id: UUID, user_id: UUID, user: CurrentUser, db: Db, publisher: Publisher
) -> Response:
    """Exclure un membre (MOD-01). Il peut revenir avec une nouvelle invitation."""
    if await get_role(db, server_id, user.user_id) != Role.ADMIN:
        raise NotAdmin()
    if user_id == user.user_id:
        raise HTTPException(400, "Pour partir, utilise DELETE /members/me")
    if not await remove_member(db, server_id, user_id):
        raise HTTPException(404, "Membre introuvable")
    await publisher.publish(server_topic(server_id), member_removed(server_id, user_id))
    return Response(status_code=204)


async def remove_member(db: Db, server_id: UUID, user_id: UUID) -> bool:
    """Supprime l'appartenance et valide. False si l'utilisateur n'était pas membre."""
    result = await db.execute(
        delete(Membership).where(
            Membership.server_id == server_id, Membership.user_id == user_id
        )
    )
    await db.commit()
    return result.rowcount == 1


def member_removed(server_id: UUID, user_id: UUID) -> Event:
    return Event(
        type="member.removed",
        data={"server_id": str(server_id), "user_id": str(user_id)},
    )
