from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import delete, func, select

from app.models import Channel, Invite, Membership, Message, Server
from app.seed import (
    ALICE_ID,
    BOB_ID,
    INVITE_CODE,
    SERVER_ID,
    channel_id,
    seed,
    uuid7,
)


async def count(session, model):
    return await session.scalar(select(func.count()).select_from(model))


async def history(client, **params):
    url = f"/api/servers/{SERVER_ID}/channels/{channel_id('general')}/messages"
    response = await client.get(url, params=params)
    assert response.status_code == 200
    return response.json()


# --- Contenu ---


async def test_creates_the_demo_server(session):
    result = await seed(session)

    assert result.created == {
        "servers": 1,
        "memberships": 2,
        "channels": 3,
        "invites": 1,
        "messages": 85,
    }


async def test_alice_is_admin_of_demo(client, login, session):
    await seed(session)
    login(ALICE_ID, "alice")

    response = await client.get("/api/servers")

    assert response.json() == [
        {
            "id": str(SERVER_ID),
            "name": "Demo",
            "role": "admin",
            "created_at": "2026-12-01T09:00:00Z",
        }
    ]


async def test_bob_is_a_user(client, login, session):
    await seed(session)
    login(BOB_ID, "bob")

    response = await client.get(f"/api/servers/{SERVER_ID}/members")

    assert [(m["username"], m["role"]) for m in response.json()] == [
        ("alice", "admin"),
        ("bob", "user"),
    ]


async def test_general_comes_first(client, login, session):
    await seed(session)
    login(BOB_ID, "bob")

    response = await client.get(f"/api/servers/{SERVER_ID}/channels")

    assert [c["name"] for c in response.json()] == ["general", "random", "dev"]


async def test_general_needs_loading_older_messages(client, login, session):
    await seed(session)
    login(BOB_ID, "bob")

    latest = await history(client)
    older = await history(client, before=latest[0]["id"])

    assert len(latest) == 50
    assert len(older) == 25
    contents = [m["content"] for m in older + latest]
    assert contents[0] == "Message 1 dans #general"
    assert contents[-1] == "Message 75 dans #general"


async def test_message_ids_follow_their_dates(session):
    await seed(session)

    dates = await session.scalars(select(Message.created_at).order_by(Message.id))

    dates = dates.all()
    assert dates == sorted(dates)


async def test_anyone_can_join_with_the_invite(client, login, session):
    await seed(session)
    login(uuid4(), "chloe")

    response = await client.post(f"/api/invites/{INVITE_CODE}/join")

    assert response.status_code == 201
    assert response.json()["id"] == str(SERVER_ID)


# --- Idempotence ---


async def test_second_run_adds_nothing(session):
    await seed(session)

    result = await seed(session)

    assert result.nothing_new
    assert await count(session, Server) == 1
    assert await count(session, Membership) == 2
    assert await count(session, Channel) == 3
    assert await count(session, Invite) == 1
    assert await count(session, Message) == 85


async def test_second_run_puts_back_a_kicked_member(session):
    await seed(session)
    await session.execute(delete(Membership).where(Membership.user_id == BOB_ID))
    await session.commit()

    result = await seed(session)

    assert result.created["memberships"] == 1
    assert await count(session, Membership) == 2


async def test_second_run_keeps_a_renamed_channel(session):
    await seed(session)
    general = await session.get(Channel, channel_id("general"))
    general.name = "accueil"
    await session.commit()

    result = await seed(session)

    assert result.nothing_new
    assert (await session.get(Channel, channel_id("general"))).name == "accueil"


# --- uuid7 ---


def test_uuid7_is_a_version_7_uuid():
    value = uuid7(datetime(2026, 12, 1, tzinfo=UTC), "x")

    assert value.version == 7
    assert value.variant == "specified in RFC 4122"


def test_uuid7_is_deterministic_and_time_ordered():
    early = datetime(2026, 12, 1, tzinfo=UTC)
    late = datetime(2026, 12, 2, tzinfo=UTC)

    assert uuid7(early, "a") == uuid7(early, "a")
    assert uuid7(early, "zzz") < uuid7(late, "a")
