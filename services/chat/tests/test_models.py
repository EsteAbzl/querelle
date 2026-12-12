from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.models import Channel, Invite, Membership, Message, Server


async def add(session, *rows):
    """Enregistre puis relit, pour récupérer les valeurs générées par PostgreSQL."""
    session.add_all(rows)
    await session.commit()
    for row in rows:
        await session.refresh(row)


async def make_server(session, name="Querelle"):
    server = Server(name=name)
    await add(session, server)
    return server


def member(server, role="user", user_id=None):
    return Membership(
        server_id=server.id, user_id=user_id or uuid4(), username="raph", role=role
    )


def invite(server, code="abc123"):
    return Invite(
        server_id=server.id,
        code=code,
        created_by=uuid4(),
        expires_at=datetime.now(UTC) + timedelta(days=1),
    )


def message(channel, server_id=None):
    return Message(
        server_id=server_id or channel.server_id,
        channel_id=channel.id,
        author_id=uuid4(),
        author_username="raph",
        content="salut",
    )


async def count(session, model):
    return await session.scalar(select(func.count()).select_from(model))


async def test_new_rows_get_generated_values(session):
    server = await make_server(session)
    channel = Channel(server_id=server.id, name="general")
    membership = member(server)
    await add(session, channel, membership)
    msg = message(channel)
    await add(session, msg)

    assert server.id.version == 7
    assert channel.id.version == 7
    assert msg.id.version == 7
    assert server.created_at.tzinfo is not None
    assert membership.joined_at.tzinfo is not None
    assert msg.deleted_at is None


async def test_server_has_only_one_admin(session):
    server = await make_server(session)

    with pytest.raises(IntegrityError):
        await add(session, member(server, "admin"), member(server, "admin"))


async def test_server_can_have_many_users(session):
    server = await make_server(session)

    await add(session, member(server, "admin"), member(server), member(server))


async def test_role_is_admin_or_user(session):
    server = await make_server(session)

    with pytest.raises(IntegrityError):
        await add(session, member(server, "moderator"))


async def test_user_joins_a_server_only_once(session):
    server = await make_server(session)
    user_id = uuid4()
    await add(session, member(server, user_id=user_id))
    session.expunge_all()

    with pytest.raises(IntegrityError):
        await add(session, member(server, user_id=user_id))


async def test_invite_code_is_unique(session):
    server = await make_server(session)

    with pytest.raises(IntegrityError):
        await add(session, invite(server, "same"), invite(server, "same"))


async def test_channel_name_is_unique_in_a_server(session):
    server = await make_server(session)

    with pytest.raises(IntegrityError):
        await add(
            session,
            Channel(server_id=server.id, name="general"),
            Channel(server_id=server.id, name="general"),
        )


async def test_two_servers_can_have_a_general_channel(session):
    first = await make_server(session, "A")
    second = await make_server(session, "B")

    await add(
        session,
        Channel(server_id=first.id, name="general"),
        Channel(server_id=second.id, name="general"),
    )


async def test_message_must_be_in_a_channel_of_its_server(session):
    server = await make_server(session, "A")
    other = await make_server(session, "B")
    channel = Channel(server_id=server.id, name="general")
    await add(session, channel)

    with pytest.raises(IntegrityError):
        await add(session, message(channel, server_id=other.id))


async def test_deleting_a_server_deletes_everything_in_it(session):
    server = await make_server(session)
    channel = Channel(server_id=server.id, name="general")
    await add(session, channel, member(server, "admin"), invite(server))
    await add(session, message(channel))

    await session.delete(server)
    await session.commit()

    for model in (Membership, Invite, Channel, Message):
        assert await count(session, model) == 0


async def test_deleting_a_server_keeps_other_servers(session):
    kept = await make_server(session, "A")
    deleted = await make_server(session, "B")
    channel = Channel(server_id=kept.id, name="general")
    await add(session, channel, member(kept, "admin"))
    await add(session, message(channel))

    await session.delete(deleted)
    await session.commit()

    assert await count(session, Message) == 1
    assert await count(session, Membership) == 1
