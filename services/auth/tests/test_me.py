from uuid import uuid4

import pytest

from app.models import User
from app.tokens import issue_access_token


@pytest.fixture
async def user(session):
    user = User(google_sub="google-1", username="raph")
    session.add(user)
    await session.commit()
    return user


def bearer(user):
    return {"Authorization": f"Bearer {issue_access_token(user)}"}


async def test_profile_of_the_connected_user(client, user):
    response = await client.get("/api/auth/me", headers=bearer(user))

    assert response.status_code == 200
    assert response.json() == {
        "id": str(user.id),
        "username": "raph",
        "created_at": user.created_at.isoformat().replace("+00:00", "Z"),
    }


async def test_profile_never_shows_the_google_id(client, user):
    response = await client.get("/api/auth/me", headers=bearer(user))

    assert "google_sub" not in response.json()
    assert "google-1" not in response.text


async def test_username_is_null_until_chosen(client, session):
    user = User(google_sub="google-2")
    session.add(user)
    await session.commit()

    response = await client.get("/api/auth/me", headers=bearer(user))

    assert response.json()["username"] is None


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer faux"}])
async def test_profile_needs_a_valid_access_token(client, headers):
    response = await client.get("/api/auth/me", headers=headers)

    assert response.status_code == 401


async def test_unknown_account_answers_404(client):
    ghost = User(id=uuid4(), username="fantome")

    response = await client.get("/api/auth/me", headers=bearer(ghost))

    assert response.status_code == 404


async def change_username(client, user, username):
    return await client.patch("/api/auth/me", json={"username": username}, headers=bearer(user))


async def test_choose_a_username(client, session):
    user = User(google_sub="google-2")
    session.add(user)
    await session.commit()

    response = await change_username(client, user, "Ultra_92-b")

    assert response.status_code == 200
    assert response.json()["username"] == "Ultra_92-b"
    await session.refresh(user)
    assert user.username == "Ultra_92-b"


async def test_username_already_taken_answers_409(client, session, user):
    other = User(google_sub="google-2")
    session.add(other)
    await session.commit()

    response = await change_username(client, other, "raph")

    assert response.status_code == 409
    await session.refresh(other)
    assert other.username is None


async def test_keeping_the_same_username_is_allowed(client, user):
    assert (await change_username(client, user, "raph")).status_code == 200


async def test_usernames_differing_by_case_are_distinct(client, session, user):
    other = User(google_sub="google-2")
    session.add(other)
    await session.commit()

    assert (await change_username(client, other, "Raph")).status_code == 200


@pytest.mark.parametrize(
    "username",
    ["ab", "a" * 33, "avec espace", "accentué", "<script>", "raph\n", "", None, 42],
)
async def test_invalid_username_answers_422(client, user, username):
    assert (await change_username(client, user, username)).status_code == 422


async def test_limits_are_accepted(client, user):
    assert (await change_username(client, user, "abc")).status_code == 200
    assert (await change_username(client, user, "a" * 32)).status_code == 200


async def test_changing_username_needs_a_valid_access_token(client):
    response = await client.patch("/api/auth/me", json={"username": "raph"})

    assert response.status_code == 401
