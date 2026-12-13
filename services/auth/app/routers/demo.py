from uuid import uuid4

from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import select

from app.cookies import set_refresh_cookie
from app.db import Db
from app.models import User
from app.routers.me import Username
from app.sessions import create_session

router = APIRouter()


class DemoLogin(BaseModel):
    # Compte de démo existant, créé par `python -m app.seed` (alice, bob). Les règles
    # d'un pseudo excluent un uuid : un compte jetable "demo:<uuid>" reste inaccessible.
    username: Username


@router.post("/demo/login", status_code=201)
async def demo_login(db: Db, body: DemoLogin | None = None):
    """Sans corps : crée un compte neuf et le connecte ; le front demande ensuite le pseudo.

    Avec {"username"} : connecte le compte de démo de ce nom. Seulement les comptes
    "demo:<pseudo>" du seed, jamais un compte Google.
    """
    if body is None:
        user = User(google_sub=f"demo:{uuid4()}")
        db.add(user)
        await db.flush()  # envoie le compte à PostgreSQL, qui génère son id
        status, needs_username = 201, True
    else:
        user = await db.scalar(select(User).where(User.google_sub == f"demo:{body.username}"))
        if user is None:
            raise HTTPException(404, "Compte de démo inconnu : lancer python -m app.seed")
        status, needs_username = 200, False
    raw_token = await create_session(db, user)  # valide le compte et la session ensemble
    response = JSONResponse({"needs_username": needs_username}, status_code=status)
    set_refresh_cookie(response, raw_token)
    return response
