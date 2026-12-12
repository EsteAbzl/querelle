import asyncio
import logging
from dataclasses import dataclass
from time import monotonic
from typing import Annotated
from uuid import UUID

import httpx2
import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

ISSUER = "querelle-auth"
AUDIENCE = "querelle"
# Les clés sont relues toutes les 5 min, ou dès qu'un token en cite une inconnue,
# mais jamais plus d'une fois toutes les 5 s : de faux tokens ne doivent pas inonder auth.
KEYS_TTL = 300
MIN_FETCH_INTERVAL = 5

logger = logging.getLogger(__name__)


class InvalidToken(Exception):
    """Le token est faux, expiré ou illisible."""


class KeysUnavailable(Exception):
    """auth n'a encore jamais répondu : impossible de vérifier le moindre token."""


@dataclass(frozen=True)
class Principal:
    """L'utilisateur connecté, d'après son access token."""

    user_id: UUID
    username: str  # vide tant que le pseudo n'est pas choisi


class AccessTokenVerifier:
    """Vérifie les access tokens avec les clés publiques d'auth. Une instance par service."""

    def __init__(self, jwks_url: str | None):
        self._jwks_url = jwks_url
        self._keys: dict[str, jwt.PyJWK] = {}
        self._fetched_at = float("-inf")
        self._attempted_at = float("-inf")
        self._lock = asyncio.Lock()

    @classmethod
    def with_jwks(cls, jwks: dict) -> "AccessTokenVerifier":
        """Vérifie avec ces clés, sans jamais rien télécharger : pour auth lui-même."""
        verifier = cls(jwks_url=None)
        verifier._keys = {key.key_id: key for key in jwt.PyJWKSet.from_dict(jwks).keys}
        return verifier

    async def verify(self, token: str) -> Principal:
        try:
            key = await self._get_key(jwt.get_unverified_header(token).get("kid"))
            claims = jwt.decode(
                token,
                key,
                algorithms=["RS256"],  # jamais lu dans le token, qui pourrait dire "none"
                issuer=ISSUER,
                audience=AUDIENCE,
                leeway=30,
                options={"require": ["iss", "aud", "sub", "exp", "username"]},
            )
            user_id = UUID(claims["sub"])
        except (jwt.PyJWTError, ValueError) as error:
            raise InvalidToken from error
        if not isinstance(claims["username"], str):
            raise InvalidToken
        return Principal(user_id=user_id, username=claims["username"])

    async def _get_key(self, kid: str | None) -> jwt.PyJWK:
        if self._should_fetch(kid):
            async with self._lock:
                # Une autre requête a pu relire les clés pendant l'attente.
                if self._should_fetch(kid):
                    await self._fetch_keys()
        if not self._keys:
            raise KeysUnavailable
        if kid not in self._keys:
            raise InvalidToken
        return self._keys[kid]

    def _should_fetch(self, kid: str | None) -> bool:
        if self._jwks_url is None:
            return False
        now = monotonic()
        outdated = now - self._fetched_at > KEYS_TTL
        return (outdated or kid not in self._keys) and (
            now - self._attempted_at > MIN_FETCH_INTERVAL
        )

    async def _fetch_keys(self) -> None:
        self._attempted_at = monotonic()
        try:
            async with httpx2.AsyncClient(timeout=2) as client:
                response = await client.get(self._jwks_url)
            response.raise_for_status()
            key_set = jwt.PyJWKSet.from_dict(response.json())
        except (httpx2.HTTPError, jwt.PyJWTError, ValueError) as error:
            # On continue avec les anciennes clés : auth en panne ne bloque pas les autres.
            logger.warning("jwks_fetch_failed", extra={"fields": {"error": repr(error)}})
            return
        self._keys = {key.key_id: key for key in key_set.keys}
        self._fetched_at = monotonic()


async def current_user(
    request: Request,
    # auto_error=False : on répond nous-mêmes, toujours de la même façon.
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))],
) -> Principal:
    """Lit et vérifie l'en-tête Authorization. Le service doit définir app.state.token_verifier."""
    try:
        if credentials is None:
            raise InvalidToken
        return await request.app.state.token_verifier.verify(credentials.credentials)
    except InvalidToken:
        raise HTTPException(401, "Token absent ou invalide", {"WWW-Authenticate": "Bearer"})
    except KeysUnavailable:
        raise HTTPException(503, "Service d'authentification indisponible")


CurrentUser = Annotated[Principal, Depends(current_user)]
