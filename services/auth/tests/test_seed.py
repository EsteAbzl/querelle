import pytest
from querelle_common.demo import ALICE, BOB
from sqlalchemy import func, select

from app.models import User
from app.seed import UsernameTaken, seed


async def count_users(session):
    return await session.scalar(select(func.count()).select_from(User))


async def test_creates_alice_and_bob(session):
    created = await seed(session)

    assert created == ["alice", "bob"]
    alice = await session.get(User, ALICE.id)
    assert (alice.google_sub, alice.username) == ("demo:alice", "alice")
    assert (await session.get(User, BOB.id)).username == "bob"


async def test_second_run_adds_nothing(session):
    await seed(session)

    created = await seed(session)

    assert created == []
    assert await count_users(session) == 2


async def test_second_run_keeps_a_new_username(session):
    await seed(session)
    alice = await session.get(User, ALICE.id)
    alice.username = "alice2"
    await session.commit()

    assert await seed(session) == []
    assert (await session.get(User, ALICE.id)).username == "alice2"


async def test_fails_when_a_demo_username_is_taken(session):
    session.add(User(google_sub="google-123", username="alice"))
    await session.commit()

    with pytest.raises(UsernameTaken, match="alice"):
        await seed(session)

    assert await count_users(session) == 1
