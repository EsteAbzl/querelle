from uuid import uuid4

import jwt
import pytest
from querelle_common.auth import InvalidToken, Principal

from app.tokens import EXPIRY_LEEWAY, TokenChecker


class StubVerifier:
    """Remplace AccessTokenVerifier : la signature est testée dans libs/common."""

    def __init__(self, principal=None):
        self.principal = principal

    async def verify(self, token):
        if self.principal is None:
            raise InvalidToken
        return self.principal


async def test_check_returns_the_user_and_the_expiry():
    principal = Principal(user_id=uuid4(), username="alice")
    token = jwt.encode(
        {"sub": str(principal.user_id), "exp": 2_000_000_000},
        "cle-de-test-assez-longue-pour-hs256",
    )

    user = await TokenChecker(StubVerifier(principal)).check(token)

    assert user.user_id == principal.user_id
    assert user.username == "alice"
    assert user.expires_at == 2_000_000_000 + EXPIRY_LEEWAY


async def test_check_propagates_invalid_tokens():
    with pytest.raises(InvalidToken):
        await TokenChecker(StubVerifier()).check("faux")
