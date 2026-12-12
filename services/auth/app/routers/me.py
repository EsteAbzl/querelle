from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, StringConstraints
from querelle_common.auth import CurrentUser
from sqlalchemy.exc import IntegrityError

from app.db import Db
from app.models import User

router = APIRouter()

Username = Annotated[
    str, StringConstraints(min_length=3, max_length=32, pattern=r"^[A-Za-z0-9_-]+$")
]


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


class UsernameUpdate(BaseModel):
    username: Username


@router.patch("/me", response_model=Profile)
async def update_me(update: UsernameUpdate, principal: CurrentUser, db: Db):
    """Choisit ou change le pseudo. Le front appelle ensuite /refresh pour l'avoir dans son token."""
    user = await get_me(principal, db)
    user.username = update.username
    try:
        # La contrainte UNIQUE de la base tranche, même si deux personnes choisissent
        # le même pseudo au même instant (vérifier avant d'écrire ne le garantirait pas).
        await db.commit()
    except IntegrityError:
        raise HTTPException(409, "Pseudo déjà pris")
    return user
