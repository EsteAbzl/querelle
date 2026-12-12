"""Vérification de l'access token envoyé dans le message auth."""

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

import jwt
from querelle_common.auth import Principal

# Même marge que querelle_common.auth : un token accepté de justesse
# ne doit pas fermer la connexion aussitôt.
EXPIRY_LEEWAY = 30  # secondes


@dataclass(frozen=True)
class AuthenticatedUser:
    user_id: UUID
    username: str
    expires_at: float  # timestamp Unix après lequel la connexion est fermée (4002)


class Verifier(Protocol):
    async def verify(self, token: str) -> Principal: ...


class TokenChecker:
    """Vérifie le token (signature, iss, aud, exp) et donne sa date d'expiration.

    La vérification est celle de querelle_common.auth. Elle ne renvoie pas `exp`,
    dont realtime a besoin pour fermer la connexion à temps : on le relit ensuite.
    Lève InvalidToken ou KeysUnavailable, comme AccessTokenVerifier.
    """

    def __init__(self, verifier: Verifier) -> None:
        self._verifier = verifier

    async def check(self, token: str) -> AuthenticatedUser:
        principal = await self._verifier.verify(token)
        # Signature déjà vérifiée juste au-dessus : on lit seulement `exp`.
        claims = jwt.decode(token, options={"verify_signature": False})
        return AuthenticatedUser(
            user_id=principal.user_id,
            username=principal.username,
            expires_at=claims["exp"] + EXPIRY_LEEWAY,
        )
