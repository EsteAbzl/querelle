"""Messages : écrire, lire l'historique, supprimer (docs/api/chat.md).

Module messages (ADR-0012) : il ne lit les appartenances que par membership.get_role
et n'importe rien des routes serveurs, invitations ou channels.
"""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel, StringConstraints
from querelle_common.auth import CurrentUser
from querelle_common.events import Event, server_topic
from querelle_common.events.service import Publisher
from sqlalchemy import func, select

from app.db import Db
from app.membership import NotAdmin, Role, get_role
from app.models import Message

router = APIRouter()

PAGE_SIZE = 50
MAX_PAGE_SIZE = 100

Content = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
]


class MessageIn(BaseModel):
    content: Content


class MessageOut(BaseModel):
    id: UUID
    server_id: UUID
    channel_id: UUID
    author_id: UUID
    author_username: str
    content: str
    created_at: datetime


def message_out(message: Message) -> MessageOut:
    return MessageOut(
        id=message.id,
        server_id=message.server_id,
        channel_id=message.channel_id,
        author_id=message.author_id,
        author_username=message.author_username,
        content=message.content,
        created_at=message.created_at,
    )


@router.post("/servers/{server_id}/channels/{channel_id}/messages", status_code=201)
async def send_message(
    server_id: UUID,
    channel_id: UUID,
    body: MessageIn,
    user: CurrentUser,
    db: Db,
    publisher: Publisher,
) -> MessageOut:
    """Écrire un message (MSG-01)."""
    await get_role(db, server_id, user.user_id, channel_id)
    message = Message(
        server_id=server_id,
        channel_id=channel_id,
        author_id=user.user_id,
        # Le pseudo du moment : le changer plus tard ne modifie pas ce message.
        author_username=user.username,
        content=body.content,
    )
    db.add(message)
    await db.commit()
    await db.refresh(message)
    out = message_out(message)
    # data = le message tel que renvoyé par l'API (docs/api/chat.md).
    event = Event(type="message.created", data=out.model_dump(mode="json"))
    await publisher.publish(server_topic(server_id), event)
    return out


@router.get("/servers/{server_id}/channels/{channel_id}/messages")
async def history(
    server_id: UUID,
    channel_id: UUID,
    user: CurrentUser,
    db: Db,
    before: UUID | None = None,
    after: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = PAGE_SIZE,
) -> list[MessageOut]:
    """Une page d'historique (MSG-03), toujours du plus ancien au plus récent.

    Sans paramètre : les derniers messages. before : ceux juste avant ce message
    (remonter). after : ceux juste après (rattrapage après une reconnexion).
    Les ids sont des UUIDv7, donc triés par date d'écriture (ADR-0007).
    """
    if before is not None and after is not None:
        raise HTTPException(422, "before et after ne vont pas ensemble")
    await get_role(db, server_id, user.user_id, channel_id)
    query = select(Message).where(
        Message.channel_id == channel_id, Message.deleted_at.is_(None)
    )
    if after is not None:
        rows = await db.scalars(
            query.where(Message.id > after).order_by(Message.id).limit(limit)
        )
        return [message_out(m) for m in rows]
    if before is not None:
        query = query.where(Message.id < before)
    # Les plus récents d'abord (index (channel_id, id DESC)), remis dans l'ordre ensuite.
    rows = await db.scalars(query.order_by(Message.id.desc()).limit(limit))
    return [message_out(m) for m in reversed(rows.all())]


@router.delete("/messages/{message_id}", status_code=204)
async def delete_message(
    message_id: UUID, user: CurrentUser, db: Db, publisher: Publisher
) -> Response:
    """Supprimer un message : son auteur (MSG-05) ou l'admin du serveur (MOD-04)."""
    message = await db.get(Message, message_id)
    if message is None or message.deleted_at is not None:
        raise HTTPException(404, "Message introuvable")
    # Le serveur est celui enregistré avec le message (ADR-0010).
    role = await get_role(db, message.server_id, user.user_id)
    if message.author_id != user.user_id and role != Role.ADMIN:
        raise NotAdmin()
    # Suppression logique (ADR-0007) : le texte est effacé, la ligne reste.
    message.deleted_at = func.now()
    message.content = ""
    await db.commit()
    event = Event(
        type="message.deleted",
        data={
            "id": str(message.id),
            "server_id": str(message.server_id),
            "channel_id": str(message.channel_id),
        },
    )
    await publisher.publish(server_topic(message.server_id), event)
    return Response(status_code=204)
