from uuid import uuid4

from sqlalchemy import func, select

from app.models import Channel, Membership, Server

# --- Créer un serveur ---


async def test_creator_becomes_admin(client, login):
    login(uuid4())

    response = await client.post("/api/servers", json={"name": "Querelle"})

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Querelle"
    assert body["role"] == "admin"


async def test_new_server_has_a_general_channel(client, login, session):
    login(uuid4())

    response = await client.post("/api/servers", json={"name": "Querelle"})

    names = await session.scalars(
        select(Channel.name).where(Channel.server_id == response.json()["id"])
    )
    assert list(names) == ["general"]


async def test_server_name_is_trimmed(client, login):
    login(uuid4())

    response = await client.post("/api/servers", json={"name": "  Querelle  "})

    assert response.json()["name"] == "Querelle"


async def test_server_name_cannot_be_blank(client, login):
    login(uuid4())

    response = await client.post("/api/servers", json={"name": "   "})

    assert response.status_code == 422


async def test_server_name_is_at_most_50_characters(client, login):
    login(uuid4())

    assert (
        await client.post("/api/servers", json={"name": "a" * 50})
    ).status_code == 201
    assert (
        await client.post("/api/servers", json={"name": "a" * 51})
    ).status_code == 422


async def test_user_without_username_cannot_create_a_server(client, login):
    login(uuid4(), username="")

    response = await client.post("/api/servers", json={"name": "Querelle"})

    assert response.status_code == 403


async def test_creating_a_server_needs_a_token(client):
    response = await client.post("/api/servers", json={"name": "Querelle"})

    assert response.status_code == 401


async def test_creating_a_server_publishes_nothing(client, login, events):
    login(uuid4())

    await client.post("/api/servers", json={"name": "Querelle"})

    assert events.published == []


# --- Mes serveurs ---


async def test_my_servers_lists_only_mine(client, login, server):
    login(server.user_id)
    await client.post("/api/servers", json={"name": "Le mien"})
    login(uuid4())
    await client.post("/api/servers", json={"name": "Pas le mien"})

    login(server.user_id)
    response = await client.get("/api/servers")

    assert response.status_code == 200
    assert [(s["name"], s["role"]) for s in response.json()] == [
        ("Querelle", "user"),
        ("Le mien", "admin"),
    ]


async def test_my_servers_updates_my_username(client, login, server, session):
    login(server.user_id, username="nouveau")

    await client.get("/api/servers")

    username = await session.scalar(
        select(Membership.username).where(Membership.user_id == server.user_id)
    )
    assert username == "nouveau"


# --- Membres ---


async def test_member_sees_the_members(client, login, server):
    login(server.user_id)

    response = await client.get(f"/api/servers/{server.id}/members")

    assert response.status_code == 200
    assert [(m["username"], m["role"]) for m in response.json()] == [
        ("admin", "admin"),
        ("user", "user"),
    ]


async def test_stranger_cannot_see_the_members(client, login, server):
    login(uuid4())

    response = await client.get(f"/api/servers/{server.id}/members")

    assert response.status_code == 403


# --- Quitter ---


async def count(session, model):
    return await session.scalar(select(func.count()).select_from(model))


async def test_member_can_leave(client, login, server, session, events):
    login(server.user_id)

    response = await client.delete(f"/api/servers/{server.id}/members/me")

    assert response.status_code == 204
    assert await count(session, Membership) == 1
    [(topic, event)] = events.published
    assert topic == f"server:{server.id}"
    assert event.type == "member.removed"
    assert event.data == {"server_id": str(server.id), "user_id": str(server.user_id)}


async def test_admin_leaving_deletes_the_server(client, login, server, session, events):
    login(server.admin_id)

    response = await client.delete(f"/api/servers/{server.id}/members/me")

    assert response.status_code == 204
    assert await count(session, Server) == 0
    assert await count(session, Channel) == 0
    assert events.types() == ["server.deleted"]
    assert events.published[0][1].data == {"server_id": str(server.id)}


async def test_stranger_cannot_leave(client, login, server, events):
    login(uuid4())

    response = await client.delete(f"/api/servers/{server.id}/members/me")

    assert response.status_code == 403
    assert events.published == []


async def test_leaving_works_even_if_redis_is_down(client, login, server, events):
    events.fail = True
    login(server.user_id)

    response = await client.delete(f"/api/servers/{server.id}/members/me")

    assert response.status_code == 204


# --- Exclure ---


async def test_admin_can_kick_a_member(client, login, server, session, events):
    login(server.admin_id)

    response = await client.delete(f"/api/servers/{server.id}/members/{server.user_id}")

    assert response.status_code == 204
    assert await count(session, Membership) == 1
    assert events.types() == ["member.removed"]
    assert events.published[0][1].data["user_id"] == str(server.user_id)


async def test_member_cannot_kick(client, login, server, events):
    login(server.user_id)

    response = await client.delete(
        f"/api/servers/{server.id}/members/{server.admin_id}"
    )

    assert response.status_code == 403
    assert events.published == []


async def test_admin_cannot_kick_themself(client, login, server):
    login(server.admin_id)

    response = await client.delete(
        f"/api/servers/{server.id}/members/{server.admin_id}"
    )

    assert response.status_code == 400


async def test_kicking_a_stranger_is_not_found(client, login, server, events):
    login(server.admin_id)

    response = await client.delete(f"/api/servers/{server.id}/members/{uuid4()}")

    assert response.status_code == 404
    assert events.published == []
