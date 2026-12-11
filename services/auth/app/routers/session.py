from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Response
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.cookies import REFRESH_COOKIE, clear_refresh_cookie, set_refresh_cookie
from app.db import get_db
from app.sessions import InvalidRefreshToken, end_session, rotate
from app.tokens import ACCESS_TOKEN_TTL, issue_access_token

router = APIRouter()

Db = Annotated[AsyncSession, Depends(get_db)]
RefreshCookie = Annotated[str | None, Cookie(alias=REFRESH_COOKIE)]


@router.post("/refresh")
async def refresh(db: Db, raw_token: RefreshCookie = None):
    """Échange le cookie refresh contre un access token (et un nouveau cookie)."""
    try:
        if raw_token is None:
            raise InvalidRefreshToken
        user, new_raw_token = await rotate(db, raw_token)
    except InvalidRefreshToken:
        response = JSONResponse({"detail": "Session absente ou expirée"}, status_code=401)
        clear_refresh_cookie(response)
        return response

    response = JSONResponse(
        {
            "access_token": issue_access_token(user),
            "token_type": "Bearer",
            "expires_in": int(ACCESS_TOKEN_TTL.total_seconds()),
        },
        headers={"Cache-Control": "no-store"},  # un token ne doit jamais rester dans un cache
    )
    if new_raw_token:  # None pendant la période de grâce : le navigateur a déjà le bon cookie
        set_refresh_cookie(response, new_raw_token)
    return response


@router.post("/logout", status_code=204)
async def logout(db: Db, raw_token: RefreshCookie = None):
    if raw_token:
        await end_session(db, raw_token)
    response = Response(status_code=204)
    clear_refresh_cookie(response)
    return response
