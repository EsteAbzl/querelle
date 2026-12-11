from fastapi import Response

from app.sessions import REFRESH_TOKEN_TTL

REFRESH_COOKIE = "refresh_token"
# HttpOnly : illisible par JavaScript. Secure : HTTPS seulement (ou localhost).
# SameSite=Strict : jamais envoyé depuis un autre site. Path : seulement vers auth.
COOKIE_ATTRIBUTES = {"path": "/api/auth", "httponly": True, "secure": True, "samesite": "strict"}


def set_refresh_cookie(response: Response, raw_token: str) -> None:
    max_age = int(REFRESH_TOKEN_TTL.total_seconds())
    response.set_cookie(REFRESH_COOKIE, raw_token, max_age=max_age, **COOKIE_ATTRIBUTES)


def clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(REFRESH_COOKIE, **COOKIE_ATTRIBUTES)
