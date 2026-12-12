"""Invitations : créer un code, rejoindre un serveur avec (docs/api/chat.md)."""

import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel
from querelle_common.auth import CurrentUser
from querelle_common.events import Event, server_topic
from querelle_common.events.service import Publisher
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from app.db import Db
from app.membership import Role, get_role
from app.models import Invite, Membership, Server
from app.routers.servers import ServerOut, require_username

router = APIRouter()

# Une invitation sert autant de fois qu'on veut pendant 7 jours.
INVITE_LIFETIME = timedelta(days=7)


class InviteOut(BaseModel):
    code: str
    server_id: UUID
    expires_at: datetime


@router.post("/servers/{server_id}/invites", status_code=201)
async def create_invite(server_id: UUID, user: CurrentUser, db: Db) -> InviteOut:
    """Tout membre peut inviter (SRV-07)."""
    await get_role(db, server_id, user.user_id)
    invite = Invite(
        server_id=server_id,
        # 8 caractères parmi 64 : impossible à deviner en essayant des codes au hasard.
        code=secrets.token_urlsafe(6),
        created_by=user.user_id,
        expires_at=datetime.now(UTC) + INVITE_LIFETIME,
    )
    db.add(invite)
    await db.commit()
    return InviteOut(
        code=invite.code, server_id=server_id, expires_at=invite.expires_at
    )


@router.post("/invites/{code}/join", status_code=201)
async def join(
    code: str, user: CurrentUser, db: Db, publisher: Publisher, response: Response
) -> ServerOut:
    """Rejoindre le serveur de l'invitation. Déjà membre : 200, sans rien changer."""
    require_username(user)
    server = await db.scalar(
        select(Server)
        .join(Invite, Invite.server_id == Server.id)
        .where(Invite.code == code, Invite.expires_at > func.now())
    )
    if server is None:
        raise HTTPException(404, "Invitation inconnue ou expirée")
    # ON CONFLICT DO NOTHING : deux « rejoindre » simultanés ne font pas d'erreur.
    added = await db.scalar(
        insert(Membership)
        .values(
            server_id=server.id,
            user_id=user.user_id,
            username=user.username,
            role=Role.USER,
        )
        .on_conflict_do_nothing()
        .returning(Membership.role)
    )
    await db.commit()
    if added is None:
        response.status_code = 200
        role = await get_role(db, server.id, user.user_id)
    else:
        role = Role.USER
        event = Event(
            type="member.added",
            data={
                "server_id": str(server.id),
                "user_id": str(user.user_id),
                "username": user.username,
                "role": role.value,
            },
        )
        await publisher.publish(server_topic(server.id), event)
    return ServerOut(
        id=server.id, name=server.name, role=role, created_at=server.created_at
    )
