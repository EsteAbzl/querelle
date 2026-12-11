from uuid import uuid4

import jwt
from fastapi.testclient import TestClient

from app.main import app
from app.models import User
from app.tokens import issue_access_token


def get_jwks():
    return TestClient(app).get("/api/auth/.well-known/jwks.json")


def test_published_key_verifies_an_issued_token():
    user = User(id=uuid4(), google_sub="google-1", username="raph")
    token = issue_access_token(user)

    keys = jwt.PyJWKSet.from_dict(get_jwks().json())
    key = keys[jwt.get_unverified_header(token)["kid"]]
    claims = jwt.decode(
        token, key, algorithms=["RS256"], audience="querelle", issuer="querelle-auth"
    )

    assert claims["sub"] == str(user.id)


def test_only_public_fields_are_published():
    [key] = get_jwks().json()["keys"]

    assert key.keys() == {"kty", "n", "e", "kid", "alg", "use"}
    assert (key["kty"], key["alg"], key["use"]) == ("RSA", "RS256", "sig")


def test_response_can_be_cached_5_minutes():
    assert get_jwks().headers["cache-control"] == "max-age=300"
