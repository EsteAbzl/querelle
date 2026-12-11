from uuid import uuid4

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.cookies import set_refresh_cookie
from app.db import Db
from app.models import User
from app.sessions import create_session

router = APIRouter()


@router.post("/demo/login", status_code=201)
async def demo_login(db: Db):
    """Crée un compte neuf et le connecte, sans Google. Le front demande ensuite le pseudo."""
    user = User(google_sub=f"demo:{uuid4()}")
    db.add(user)
    await db.flush()  # envoie le compte à PostgreSQL, qui génère son id
    raw_token = await create_session(db, user)  # valide le compte et la session ensemble
    response = JSONResponse({"needs_username": True}, status_code=201)
    set_refresh_cookie(response, raw_token)
    return response
