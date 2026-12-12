from uuid import uuid4

from app.models import Channel, Message, Server


def messages_url(server, channel_id=None):
    return (
        f"/api/servers/{server.id}/channels/{channel_id or server.channel_id}/messages"
    )


async def send(client, server, content="salut"):
    response = await client.post(messages_url(server), json={"content": content})
    assert response.status_code == 201
    return response.json()


async def contents(client, server, **params):
    response = await client.get(messages_url(server), params=params)
    assert response.status_code == 200
    return [m["content"] for m in response.json()]


# --- Écrire ---


async def test_member_can_send_a_message(client, login, server, events):
    login(server.user_id, username="raph")

    response = await client.post(messages_url(server), json={"content": "  salut  "})

    assert response.status_code == 201
    body = response.json()
    assert body["content"] == "salut"
    assert body["author_id"] == str(server.user_id)
    assert body["author_username"] == "raph"
    assert body["server_id"] == str(server.id)
    assert body["channel_id"] == str(server.channel_id)
    [(topic, event)] = events.published
    assert topic == f"server:{server.id}"
    assert event.type == "message.created"
    assert event.data == body  # le message tel que renvoyé par l'API


async def test_message_is_1_to_2000_characters(client, login, server):
    login(server.user_id)

    for content, status in [
        ("", 422),
        ("  \n ", 422),
        ("a" * 2001, 422),
        ("a" * 2000, 201),
    ]:
        response = await client.post(messages_url(server), json={"content": content})
        assert response.status_code == status, content


async def test_stranger_cannot_send_a_message(client, login, server, events):
    login(uuid4())

    response = await client.post(messages_url(server), json={"content": "salut"})

    assert response.status_code == 403
    assert events.published == []


async def test_message_in_a_channel_of_another_server_is_refused(
    client, login, server, session
):
    other = Server(name="Autre")
    session.add(other)
    await session.flush()
    elsewhere = Channel(server_id=other.id, name="general")
    session.add(elsewhere)
    await session.commit()
    login(server.user_id)

    response = await client.post(
        messages_url(server, elsewhere.id), json={"content": "salut"}
    )

    assert response.status_code == 404


async def test_changing_username_keeps_old_messages(client, login, server):
    login(server.user_id, username="ancien")
    await send(client, server)
    login(server.user_id, username="nouveau")

    response = await client.get(messages_url(server))

    assert response.json()[0]["author_username"] == "ancien"


# --- Historique ---


async def test_history_is_oldest_first(client, login, server):
    login(server.user_id)
    for content in ["1", "2", "3"]:
        await send(client, server, content)

    assert await contents(client, server) == ["1", "2", "3"]


async def test_history_returns_the_latest_messages(client, login, server):
    login(server.user_id)
    for i in range(5):
        await send(client, server, str(i))

    assert await contents(client, server, limit=2) == ["3", "4"]


async def test_before_returns_older_messages(client, login, server):
    login(server.user_id)
    sent = [await send(client, server, str(i)) for i in range(5)]

    assert await contents(client, server, before=sent[3]["id"], limit=2) == ["1", "2"]


async def test_after_returns_newer_messages(client, login, server):
    login(server.user_id)
    sent = [await send(client, server, str(i)) for i in range(5)]

    assert await contents(client, server, after=sent[1]["id"], limit=2) == ["2", "3"]


async def test_before_and_after_cannot_be_combined(client, login, server):
    login(server.user_id)
    message = await send(client, server)

    response = await client.get(
        messages_url(server), params={"before": message["id"], "after": message["id"]}
    )

    assert response.status_code == 422


async def test_limit_is_1_to_100(client, login, server):
    login(server.user_id)

    for limit, status in [(0, 422), (101, 422), (100, 200)]:
        response = await client.get(messages_url(server), params={"limit": limit})
        assert response.status_code == status, limit


async def test_history_only_shows_this_channel(client, login, server):
    login(server.admin_id)
    other = (
        await client.post(f"/api/servers/{server.id}/channels", json={"name": "jeux"})
    ).json()
    await client.post(messages_url(server, other["id"]), json={"content": "ailleurs"})
    await send(client, server, "ici")

    assert await contents(client, server) == ["ici"]


async def test_stranger_cannot_read_the_history(client, login, server):
    login(uuid4())

    response = await client.get(messages_url(server))

    assert response.status_code == 403


async def test_kicked_member_loses_the_history_at_once(client, login, server):
    login(server.admin_id)
    await client.delete(f"/api/servers/{server.id}/members/{server.user_id}")
    login(server.user_id)

    response = await client.get(messages_url(server))

    assert response.status_code == 403


# --- Supprimer ---


async def test_author_can_delete_their_message(client, login, server, session, events):
    login(server.user_id)
    message = await send(client, server)
    events.published.clear()

    response = await client.delete(f"/api/messages/{message['id']}")

    assert response.status_code == 204
    assert await contents(client, server) == []
    [(topic, event)] = events.published
    assert topic == f"server:{server.id}"
    assert event.type == "message.deleted"
    assert event.data == {
        "id": message["id"],
        "server_id": str(server.id),
        "channel_id": str(server.channel_id),
    }


async def test_deleted_message_is_kept_without_its_text(client, login, server, session):
    login(server.user_id)
    message = await send(client, server, "secret")

    await client.delete(f"/api/messages/{message['id']}")

    row = await session.get(Message, message["id"])
    assert row.deleted_at is not None
    assert row.content == ""


async def test_admin_can_delete_any_message(client, login, server):
    login(server.user_id)
    message = await send(client, server)
    login(server.admin_id)

    response = await client.delete(f"/api/messages/{message['id']}")

    assert response.status_code == 204


async def test_member_cannot_delete_someone_elses_message(
    client, login, server, events
):
    login(server.admin_id)
    message = await send(client, server)
    events.published.clear()
    login(server.user_id)

    response = await client.delete(f"/api/messages/{message['id']}")

    assert response.status_code == 403
    assert events.published == []


async def test_stranger_cannot_delete_a_message(client, login, server):
    login(server.user_id)
    message = await send(client, server)
    login(uuid4())

    response = await client.delete(f"/api/messages/{message['id']}")

    assert response.status_code == 403


async def test_deleting_twice_is_not_found(client, login, server):
    login(server.user_id)
    message = await send(client, server)
    await client.delete(f"/api/messages/{message['id']}")

    response = await client.delete(f"/api/messages/{message['id']}")

    assert response.status_code == 404


async def test_deleting_an_unknown_message_is_not_found(client, login, server):
    login(server.user_id)

    response = await client.delete(f"/api/messages/{uuid4()}")

    assert response.status_code == 404
