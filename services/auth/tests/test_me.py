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
