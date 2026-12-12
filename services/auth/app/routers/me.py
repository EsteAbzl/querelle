from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from querelle_common.auth import CurrentUser

from app.db import Db
from app.models import User

router = APIRouter()


class Profile(BaseModel):
    """Ce que le front voit d'un compte : jamais google_sub."""

    id: UUID
    username: str | None  # null tant que le pseudo n'est pas choisi
    created_at: datetime


@router.get("/me", response_model=Profile)
async def get_me(principal: CurrentUser, db: Db):
    user = await db.get(User, principal.user_id)
    if user is None:  # token valide, mais compte introuvable en base
        raise HTTPException(404, "Compte introuvable")
    return user
