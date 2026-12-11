import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import RefreshToken, User

REFRESH_TOKEN_TTL = timedelta(days=7)


class InvalidRefreshToken(Exception):
    """Le token est inconnu, expiré, révoqué ou déjà utilisé."""


async def create_session(db: AsyncSession, user: User) -> str:
    """Ouvre une session et renvoie son premier refresh token."""
    raw_token = _add_token(db, user.id, family_id=uuid4())
    await db.commit()
    return raw_token


async def rotate(db: AsyncSession, raw_token: str) -> tuple[User, str]:
    """Échange un refresh token contre le suivant."""
    now = datetime.now(UTC)
    # FOR UPDATE : deux requêtes simultanées avec le même token passent l'une après l'autre.
    token = await db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == _hash(raw_token)).with_for_update()
    )
    if token is None or token.expires_at <= now or token.revoked_at or token.used_at:
        raise InvalidRefreshToken

    token.used_at = now
    new_raw_token = _add_token(db, token.user_id, token.family_id)
    user = await db.get_one(User, token.user_id)
    await db.commit()
    return user, new_raw_token


def _add_token(db: AsyncSession, user_id: UUID, family_id: UUID) -> str:
    raw_token = secrets.token_urlsafe(32)
    db.add(
        RefreshToken(
            user_id=user_id,
            family_id=family_id,
            token_hash=_hash(raw_token),
            expires_at=datetime.now(UTC) + REFRESH_TOKEN_TTL,
        )
    )
    return raw_token


def _hash(raw_token: str) -> str:
    # SHA-256 suffit : le token est aléatoire, donc impossible à deviner, contrairement à un mot de passe.
    return hashlib.sha256(raw_token.encode()).hexdigest()
