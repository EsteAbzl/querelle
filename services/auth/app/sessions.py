import hashlib
import logging
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import RefreshToken, User

REFRESH_TOKEN_TTL = timedelta(days=7)
# Plusieurs onglets partagent le cookie et peuvent l'envoyer presque en même temps.
REUSE_GRACE = timedelta(seconds=10)

logger = logging.getLogger(__name__)


class InvalidRefreshToken(Exception):
    """Le token est inconnu, expiré, révoqué, ou volé."""


async def create_session(db: AsyncSession, user: User) -> str:
    """Ouvre une session et renvoie son premier refresh token."""
    raw_token = _add_token(db, user.id, family_id=uuid4())
    await db.commit()
    return raw_token


async def rotate(db: AsyncSession, raw_token: str) -> tuple[User, str | None]:
    """Échange un refresh token contre le suivant.

    Renvoie None à la place du nouveau token si un autre onglet vient de faire la rotation :
    le navigateur a déjà reçu le nouveau cookie.
    """
    now = datetime.now(UTC)
    # FOR UPDATE : deux requêtes simultanées avec le même token passent l'une après l'autre.
    token = await db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == _hash(raw_token)).with_for_update()
    )
    if token is None or token.expires_at <= now or token.revoked_at:
        raise InvalidRefreshToken
    user = await db.get_one(User, token.user_id)

    if token.used_at is None:
        token.used_at = now
        new_raw_token = _add_token(db, token.user_id, token.family_id)
        await db.commit()
        return user, new_raw_token

    if now - token.used_at <= REUSE_GRACE:
        return user, None

    # Un token utilisé depuis longtemps revient : quelqu'un l'a copié.
    # On ne sait pas qui est le vrai utilisateur, donc toute la session est coupée.
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == token.family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    await db.commit()
    logger.warning(
        "refresh_token_reuse_detected",
        extra={"fields": {"user_id": token.user_id, "family_id": token.family_id}},
    )
    raise InvalidRefreshToken


async def end_session(db: AsyncSession, raw_token: str) -> None:
    """Déconnexion : révoque tous les tokens de la session. Sans effet si le token est inconnu."""
    family_id = (
        select(RefreshToken.family_id)
        .where(RefreshToken.token_hash == _hash(raw_token))
        .scalar_subquery()
    )
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )
    await db.commit()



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
