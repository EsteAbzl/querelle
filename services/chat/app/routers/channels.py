"""Channels d'un serveur (docs/api/chat.md)."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, StringConstraints
from querelle_common.auth import CurrentUser
from querelle_common.events import Event, server_topic
from querelle_common.events.service import Publisher
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.db import Db
from app.membership import ChannelNotFound, NotAdmin, Role, get_role
from app.models import Channel

router = APIRouter()

ChannelName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)
]


class ChannelIn(BaseModel):
    name: ChannelName


class ChannelOut(BaseModel):
    id: UUID
    server_id: UUID
    name: str
    created_at: datetime


def channel_out(channel: Channel) -> ChannelOut:
    return ChannelOut(
        id=channel.id,
        server_id=channel.server_id,
        name=channel.name,
        created_at=channel.created_at,
    )


async def require_admin(db: Db, server_id: UUID, user: CurrentUser) -> None:
    if await get_role(db, server_id, user.user_id) != Role.ADMIN:
        raise NotAdmin()


async def save_name(db: Db, channel: Channel) -> None:
    """Valide en base ; 409 si le serveur a déjà un channel de ce nom."""
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, "Ce serveur a déjà un channel de ce nom") from None
    await db.refresh(channel)


@router.post("/servers/{server_id}/channels", status_code=201)
async def create_channel(
    server_id: UUID, body: ChannelIn, user: CurrentUser, db: Db, publisher: Publisher
) -> ChannelOut:
    """Ajouter un channel (CH-01, admin)."""
    await require_admin(db, server_id, user)
    channel = Channel(server_id=server_id, name=body.name)
    db.add(channel)
    await save_name(db, channel)
    out = channel_out(channel)
    event = Event(
        type="channel.created",
        data={
            "server_id": str(server_id),
            "channel_id": str(channel.id),
            "name": channel.name,
            # Même format de date que la réponse REST.
            "created_at": out.model_dump(mode="json")["created_at"],
        },
    )
    await publisher.publish(server_topic(server_id), event)
    return out


@router.get("/servers/{server_id}/channels")
async def channels(server_id: UUID, user: CurrentUser, db: Db) -> list[ChannelOut]:
    """Les channels du serveur, du plus ancien (general) au plus récent."""
    await get_role(db, server_id, user.user_id)
    rows = await db.scalars(
        select(Channel)
        .where(Channel.server_id == server_id)
        .order_by(Channel.created_at, Channel.id)
    )
    return [channel_out(channel) for channel in rows]


@router.patch("/channels/{channel_id}")
async def rename_channel(
    channel_id: UUID, body: ChannelIn, user: CurrentUser, db: Db, publisher: Publisher
) -> ChannelOut:
    """Renommer un channel (CH-02, admin). Le serveur est celui du channel."""
    channel = await db.get(Channel, channel_id)
    if channel is None:
        raise ChannelNotFound()
    await require_admin(db, channel.server_id, user)
    if channel.name == body.name:
        return channel_out(channel)  # rien à changer, rien à publier
    channel.name = body.name
    await save_name(db, channel)
    event = Event(
        type="channel.renamed",
        data={
            "server_id": str(channel.server_id),
            "channel_id": str(channel.id),
            "name": channel.name,
        },
    )
    await publisher.publish(server_topic(channel.server_id), event)
    return channel_out(channel)
