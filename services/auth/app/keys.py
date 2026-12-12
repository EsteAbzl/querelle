import hashlib
from functools import cache

from cryptography.hazmat.primitives import serialization
from jwt.algorithms import RSAAlgorithm
from querelle_common.auth import AccessTokenVerifier, Principal

from app.config import settings


@cache
def private_key():
    return serialization.load_pem_private_key(
        settings.jwt_private_key_file.read_bytes(), password=None
    )


@cache
def key_id() -> str:
    """Empreinte de la clé publique : change d'elle-même si on change de clé."""
    public_der = private_key().public_key().public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    return hashlib.sha256(public_der).hexdigest()[:16]


def public_jwks() -> dict:
    """Clé publique au format JWKS : seuls les champs publics, listés un par un."""
    public_key = RSAAlgorithm.to_jwk(private_key().public_key(), as_dict=True)
    return {
        "keys": [
            {
                "kty": "RSA",
                "n": public_key["n"],
                "e": public_key["e"],
                "kid": key_id(),
                "alg": "RS256",
                "use": "sig",
            }
        ]
    }


class OwnKeyVerifier:
    """Vérifie les access tokens avec la clé d'auth, sans la télécharger.

    La clé n'est lue qu'à la première requête : le service démarre même avant qu'elle existe.
    """

    async def verify(self, token: str) -> Principal:
        return await _verifier().verify(token)


@cache
def _verifier() -> AccessTokenVerifier:
    return AccessTokenVerifier.with_jwks(public_jwks())
