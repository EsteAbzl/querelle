from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import select, update

from app.models import Invite, Membership


async def new_invite(client, login, server):
    login(server.user_id)
    response = await client.post(f"/api/servers/{server.id}/invites")
    return response.json()["code"]


# --- Créer une invitation ---


async def test_member_can_create_an_invite(client, login, server):
    login(server.user_id)

    response = await client.post(f"/api/servers/{server.id}/invites")

    assert response.status_code == 201
    body = response.json()
    assert len(body["code"]) == 8
    assert body["server_id"] == str(server.id)


async def test_invite_expires_after_7_days(client, login, server):
    login(server.user_id)

    response = await client.post(f"/api/servers/{server.id}/invites")

    expires_at = datetime.fromisoformat(response.json()["expires_at"])
    assert abs(expires_at - (datetime.now(UTC) + timedelta(days=7))) < timedelta(
        minutes=1
    )


async def test_each_invite_gets_a_new_code(client, login, server):
    assert await new_invite(client, login, server) != await new_invite(
        client, login, server
    )


async def test_stranger_cannot_create_an_invite(client, login, server):
    login(uuid4())

    response = await client.post(f"/api/servers/{server.id}/invites")

    assert response.status_code == 403


# --- Rejoindre ---


async def test_joining_makes_a_user_member(client, login, server, session, events):
    code = await new_invite(client, login, server)
    newcomer = uuid4()
    login(newcomer, username="nouveau")

    response = await client.post(f"/api/invites/{code}/join")

    assert response.status_code == 201
    assert response.json()["id"] == str(server.id)
    assert response.json()["role"] == "user"
    membership = await session.get(Membership, (server.id, newcomer))
    assert membership.username == "nouveau"
    [(topic, event)] = events.published
    assert topic == f"server:{server.id}"
    assert event.type == "member.added"
    assert event.data == {
        "server_id": str(server.id),
        "user_id": str(newcomer),
        "username": "nouveau",
        "role": "user",
    }


async def test_invite_can_be_used_several_times(client, login, server):
    code = await new_invite(client, login, server)

    for _ in range(2):
        login(uuid4())
        assert (await client.post(f"/api/invites/{code}/join")).status_code == 201


async def test_joining_twice_changes_nothing(client, login, server, events):
    code = await new_invite(client, login, server)
    login(server.admin_id, username="admin")

    response = await client.post(f"/api/invites/{code}/join")

    assert response.status_code == 200
    assert response.json()["role"] == "admin"  # l'admin reste admin
    assert events.published == []


async def test_unknown_code_is_not_found(client, login, server):
    login(uuid4())

    response = await client.post("/api/invites/inconnu/join")

    assert response.status_code == 404


async def test_expired_invite_is_not_found(client, login, server, session):
    code = await new_invite(client, login, server)
    await session.execute(
        update(Invite).values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
    )
    await session.commit()
    login(uuid4())

    response = await client.post(f"/api/invites/{code}/join")

    assert response.status_code == 404


async def test_user_without_username_cannot_join(client, login, server):
    code = await new_invite(client, login, server)
    login(uuid4(), username="")

    response = await client.post(f"/api/invites/{code}/join")

    assert response.status_code == 403


async def test_kicked_member_can_come_back_with_an_invite(
    client, login, server, session
):
    login(server.admin_id)
    await client.delete(f"/api/servers/{server.id}/members/{server.user_id}")
    login(server.admin_id)
    code = (await client.post(f"/api/servers/{server.id}/invites")).json()["code"]
    login(server.user_id)

    response = await client.post(f"/api/invites/{code}/join")

    assert response.status_code == 201
    roles = await session.scalars(
        select(Membership.role).where(Membership.user_id == server.user_id)
    )
    assert list(roles) == ["user"]


async def test_invites_disappear_with_their_server(client, login, server, session):
    await new_invite(client, login, server)
    login(server.admin_id)

    await client.delete(f"/api/servers/{server.id}/members/me")

    assert list(await session.scalars(select(Invite))) == []
