from uuid import uuid4

import pytest

from app.membership import ChannelNotFound, NotMember, Role, get_role
from app.models import Channel, Server


async def test_admin_gets_admin_role(session, server):
    assert await get_role(session, server.id, server.admin_id) == Role.ADMIN


async def test_member_gets_user_role(session, server):
    assert await get_role(session, server.id, server.user_id) == Role.USER


async def test_stranger_is_not_a_member(session, server):
    with pytest.raises(NotMember):
        await get_role(session, server.id, uuid4())


async def test_unknown_server_is_not_a_member(session, server):
    with pytest.raises(NotMember):
        await get_role(session, uuid4(), server.user_id)


async def test_channel_of_the_server_is_accepted(session, server):
    role = await get_role(session, server.id, server.user_id, server.channel_id)

    assert role == Role.USER


async def test_unknown_channel_is_not_found(session, server):
    with pytest.raises(ChannelNotFound):
        await get_role(session, server.id, server.user_id, uuid4())


async def test_channel_of_another_server_is_not_found(session, server):
    other = Server(name="Autre")
    session.add(other)
    await session.flush()
    elsewhere = Channel(server_id=other.id, name="general")
    session.add(elsewhere)
    await session.commit()

    with pytest.raises(ChannelNotFound):
        await get_role(session, server.id, server.user_id, elsewhere.id)


async def test_stranger_learns_nothing_about_channels(session, server):
    with pytest.raises(NotMember):
        await get_role(session, server.id, uuid4(), uuid4())
