from fastapi import APIRouter, HTTPException, Request

from app import google
from app.config import settings

router = APIRouter()


@router.get("/google/login")
async def google_login(request: Request):
    """Envoie le navigateur chez Google, qui le renverra sur /google/callback."""
    if not google.is_configured():
        raise HTTPException(503, "Connexion Google non configurée")
    callback_url = f"{settings.public_base_url}/api/auth/google/callback"
    return await google.google().authorize_redirect(request, callback_url)
