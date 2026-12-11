import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import RefreshToken, User
from app.sessions import InvalidRefreshToken, create_session, rotate


@pytest.fixture
async def user(session):
    user = User(google_sub="google-1")
    session.add(user)
    await session.commit()
    return user


async def stored_tokens(session):
    """Tokens en base, du plus ancien au plus récent."""
    return list(await session.scalars(select(RefreshToken).order_by(RefreshToken.id)))


async def test_session_lasts_7_days(session, user):
    await create_session(session, user)

    [token] = await stored_tokens(session)
    remaining = token.expires_at - datetime.now(UTC)
    assert token.user_id == user.id
    assert timedelta(days=7, minutes=-1) < remaining <= timedelta(days=7)


async def test_raw_token_is_never_stored(session, user):
    raw_token = await create_session(session, user)

    [token] = await stored_tokens(session)
    assert len(raw_token) >= 43  # 256 bits aléatoires
    assert raw_token not in [str(value) for value in vars(token).values()]


async def test_two_sessions_are_independent(session, user):
    assert await create_session(session, user) != await create_session(session, user)

    first, second = await stored_tokens(session)
    assert first.family_id != second.family_id


async def test_rotation_replaces_the_token_in_the_same_session(session, user):
    first_raw = await create_session(session, user)

    rotated_user, second_raw = await rotate(session, first_raw)

    assert rotated_user.id == user.id
    assert second_raw != first_raw
    first, second = await stored_tokens(session)
    assert first.used_at is not None
    assert second.used_at is None
    assert first.family_id == second.family_id
    assert second.expires_at > first.expires_at


async def test_new_token_can_be_rotated_again(session, user):
    _, second_raw = await rotate(session, await create_session(session, user))

    await rotate(session, second_raw)


async def test_unknown_token_is_refused(session):
    with pytest.raises(InvalidRefreshToken):
        await rotate(session, "inconnu")


async def test_used_token_is_refused(session, user):
    raw_token = await create_session(session, user)
    await rotate(session, raw_token)

    with pytest.raises(InvalidRefreshToken):
        await rotate(session, raw_token)


@pytest.mark.parametrize(
    "column",
    [
        pytest.param("expires_at", id="expiré"),
        pytest.param("revoked_at", id="révoqué"),
    ],
)
async def test_expired_or_revoked_token_is_refused(session, user, column):
    raw_token = await create_session(session, user)
    [token] = await stored_tokens(session)
    setattr(token, column, datetime.now(UTC) - timedelta(seconds=1))
    await session.commit()

    with pytest.raises(InvalidRefreshToken):
        await rotate(session, raw_token)

    assert len(await stored_tokens(session)) == 1


async def test_simultaneous_rotations_create_a_single_token(engine, session, user):
    raw_token = await create_session(session, user)

    start = asyncio.Barrier(5)

    async def rotate_in_own_session():
        async with AsyncSession(engine) as own_session:
            # Tout le monde se connecte d'abord, sinon les requêtes ne se croisent pas.
            await own_session.connection()
            await start.wait()
            await rotate(own_session, raw_token)

    results = await asyncio.gather(
        *(rotate_in_own_session() for _ in range(5)), return_exceptions=True
    )

    assert results.count(None) == 1
    assert sum(isinstance(result, InvalidRefreshToken) for result in results) == 4
    assert len(await stored_tokens(session)) == 2
