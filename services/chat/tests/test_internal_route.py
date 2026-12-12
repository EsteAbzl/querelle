from uuid import uuid4

from app.models import Channel, Server


def url(server_id, user_id):
    return f"/internal/servers/{server_id}/members/{user_id}"


async def test_member_gets_its_role(client, server):
    response = await client.get(url(server.id, server.user_id))

    assert response.status_code == 200
    assert response.json() == {"role": "user"}


async def test_admin_gets_admin_role(client, server):
    response = await client.get(url(server.id, server.admin_id))

    assert response.json() == {"role": "admin"}


async def test_stranger_is_forbidden(client, server):
    response = await client.get(url(server.id, uuid4()))

    assert response.status_code == 403


async def test_unknown_server_is_forbidden(client, server):
    response = await client.get(url(uuid4(), server.user_id))

    assert response.status_code == 403


async def test_channel_of_the_server_is_accepted(client, server):
    response = await client.get(
        url(server.id, server.user_id), params={"channel_id": str(server.channel_id)}
    )

    assert response.status_code == 200
    assert response.json() == {"role": "user"}


async def test_channel_of_another_server_is_not_found(client, server, session):
    other = Server(name="Autre")
    session.add(other)
    await session.flush()
    elsewhere = Channel(server_id=other.id, name="general")
    session.add(elsewhere)
    await session.commit()

    response = await client.get(
        url(server.id, server.user_id), params={"channel_id": str(elsewhere.id)}
    )

    assert response.status_code == 404


async def test_invalid_id_is_rejected(client, server):
    response = await client.get(url("pas-un-uuid", server.user_id))

    assert response.status_code == 422
