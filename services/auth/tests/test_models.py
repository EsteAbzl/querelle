from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError

from app.models import RefreshToken, User


async def add(session, *rows):
    """Enregistre puis relit, pour récupérer les valeurs générées par PostgreSQL."""
    session.add_all(rows)
    await session.commit()
    for row in rows:
        await session.refresh(row)


def make_token(user_id, token_hash="hash"):
    return RefreshToken(
        user_id=user_id,
        family_id=uuid4(),
        token_hash=token_hash,
        expires_at=datetime.now(UTC) + timedelta(days=7),
    )


async def test_new_user_gets_generated_values(session):
    user = User(google_sub="google-1")
    await add(session, user)

    assert user.id.version == 7
    assert user.created_at.tzinfo is not None
    assert user.username is None


async def test_several_users_can_have_no_username_yet(session):
    await add(session, User(google_sub="google-1"), User(google_sub="google-2"))


async def test_google_sub_is_unique(session):
    with pytest.raises(IntegrityError):
        await add(session, User(google_sub="google-1"), User(google_sub="google-1"))


async def test_username_is_unique(session):
    with pytest.raises(IntegrityError):
        await add(
            session,
            User(google_sub="google-1", username="raph"),
            User(google_sub="google-2", username="raph"),
        )


async def test_username_is_case_sensitive(session):
    await add(
        session,
        User(google_sub="google-1", username="raph"),
        User(google_sub="google-2", username="Raph"),
    )


async def test_new_refresh_token_is_neither_used_nor_revoked(session):
    user = User(google_sub="google-1")
    await add(session, user)
    token = make_token(user.id)
    await add(session, token)

    assert token.id.version == 7
    assert token.created_at.tzinfo is not None
    assert token.used_at is None
    assert token.revoked_at is None


async def test_refresh_token_needs_an_existing_user(session):
    with pytest.raises(IntegrityError):
        await add(session, make_token(uuid4()))


async def test_token_hash_is_unique(session):
    user = User(google_sub="google-1")
    await add(session, user)

    with pytest.raises(IntegrityError):
        await add(session, make_token(user.id, "same"), make_token(user.id, "same"))
