from fastapi import APIRouter, Response
from jwt.algorithms import RSAAlgorithm

from app.keys import key_id, private_key

router = APIRouter()


@router.get("/.well-known/jwks.json")
async def jwks(response: Response):
    """Clé publique, pour que les autres services vérifient les access tokens."""
    public_key = RSAAlgorithm.to_jwk(private_key().public_key(), as_dict=True)
    response.headers["Cache-Control"] = "max-age=300"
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
