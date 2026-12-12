from fastapi import APIRouter, Response

from app.keys import public_jwks

router = APIRouter()


@router.get("/.well-known/jwks.json")
async def jwks(response: Response):
    """Clé publique, pour que les autres services vérifient les access tokens."""
    response.headers["Cache-Control"] = "max-age=300"
    return public_jwks()
