from uuid import uuid4

from app.models import Channel, Server


def channels_url(server):
    return f"/api/servers/{server.id}/channels"


# --- Ajouter ---


async def test_admin_can_add_a_channel(client, login, server, events):
    login(server.admin_id)

    response = await client.post(channels_url(server), json={"name": "  jeux  "})

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "jeux"
    assert body["server_id"] == str(server.id)
    [(topic, event)] = events.published
    assert topic == f"server:{server.id}"
    assert event.type == "channel.created"
    assert event.data == {
        "server_id": str(server.id),
        "channel_id": body["id"],
        "name": "jeux",
        "created_at": body["created_at"],
    }


async def test_member_cannot_add_a_channel(client, login, server, events):
    login(server.user_id)

    response = await client.post(channels_url(server), json={"name": "jeux"})

    assert response.status_code == 403
    assert events.published == []


async def test_stranger_cannot_add_a_channel(client, login, server):
    login(uuid4())

    response = await client.post(channels_url(server), json={"name": "jeux"})

    assert response.status_code == 403


async def test_channel_name_is_unique_in_the_server(client, login, server, events):
    login(server.admin_id)

    response = await client.post(channels_url(server), json={"name": "general"})

    assert response.status_code == 409
    assert events.published == []


async def test_channel_name_is_1_to_30_characters(client, login, server):
    login(server.admin_id)

    for name, status in [("", 422), ("   ", 422), ("a" * 31, 422), ("a" * 30, 201)]:
        response = await client.post(channels_url(server), json={"name": name})
        assert response.status_code == status, name


# --- Lister ---


async def test_member_sees_the_channels_oldest_first(client, login, server):
    login(server.admin_id)
    await client.post(channels_url(server), json={"name": "jeux"})
    login(server.user_id)

    response = await client.get(channels_url(server))

    assert response.status_code == 200
    assert [c["name"] for c in response.json()] == ["general", "jeux"]


async def test_stranger_cannot_see_the_channels(client, login, server):
    login(uuid4())

    response = await client.get(channels_url(server))

    assert response.status_code == 403


# --- Renommer ---


async def test_admin_can_rename_a_channel(client, login, server, events):
    login(server.admin_id)

    response = await client.patch(
        f"/api/channels/{server.channel_id}", json={"name": "accueil"}
    )

    assert response.status_code == 200
    assert response.json()["name"] == "accueil"
    assert events.types() == ["channel.renamed"]
    assert events.published[0][1].data == {
        "server_id": str(server.id),
        "channel_id": str(server.channel_id),
        "name": "accueil",
    }


async def test_renaming_to_the_same_name_publishes_nothing(
    client, login, server, events
):
    login(server.admin_id)

    response = await client.patch(
        f"/api/channels/{server.channel_id}", json={"name": "general"}
    )

    assert response.status_code == 200
    assert events.published == []


async def test_renaming_to_a_taken_name_is_a_conflict(client, login, server, events):
    login(server.admin_id)
    await client.post(channels_url(server), json={"name": "jeux"})
    events.published.clear()

    response = await client.patch(
        f"/api/channels/{server.channel_id}", json={"name": "jeux"}
    )

    assert response.status_code == 409
    assert events.published == []


async def test_member_cannot_rename_a_channel(client, login, server):
    login(server.user_id)

    response = await client.patch(
        f"/api/channels/{server.channel_id}", json={"name": "x"}
    )

    assert response.status_code == 403


async def test_renaming_an_unknown_channel_is_not_found(client, login, server):
    login(server.admin_id)

    response = await client.patch(f"/api/channels/{uuid4()}", json={"name": "x"})

    assert response.status_code == 404


async def test_admin_of_another_server_cannot_rename(client, login, server, session):
    other = Server(name="Autre")
    session.add(other)
    await session.flush()
    elsewhere = Channel(server_id=other.id, name="general")
    session.add(elsewhere)
    await session.commit()
    login(server.admin_id)

    response = await client.patch(f"/api/channels/{elsewhere.id}", json={"name": "x"})

    assert response.status_code == 403
