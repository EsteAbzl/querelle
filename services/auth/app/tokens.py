from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt

from app.keys import key_id, private_key
from app.models import User

ISSUER = "querelle-auth"
AUDIENCE = "querelle"
ACCESS_TOKEN_TTL = timedelta(minutes=15)


def issue_access_token(user: User) -> str:
    now = datetime.now(UTC)
    claims = {
        "iss": ISSUER,
        "aud": AUDIENCE,
        "sub": str(user.id),
        "username": user.username or "",
        "iat": now,
        "exp": now + ACCESS_TOKEN_TTL,
        "jti": str(uuid4()),
    }
    return jwt.encode(claims, private_key(), algorithm="RS256", headers={"kid": key_id()})
