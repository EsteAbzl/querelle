import time
from uuid import uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from app.models import User
from app.tokens import issue_access_token


def decode(token, key):
    return jwt.decode(
        token, key.public_key(), algorithms=["RS256"], audience="querelle", issuer="querelle-auth"
    )


def make_user(username="raph"):
    return User(id=uuid4(), google_sub="google-1", username=username)


def test_token_identifies_the_user(signing_key):
    user = make_user()

    claims = decode(issue_access_token(user), signing_key)

    assert claims["sub"] == str(user.id)
    assert claims["username"] == "raph"


def test_token_contains_only_the_agreed_claims(signing_key):
    # google_sub ne doit pas fuiter vers les autres services.
    claims = decode(issue_access_token(make_user()), signing_key)

    assert claims.keys() == {"iss", "aud", "sub", "username", "iat", "exp", "jti"}


def test_token_lasts_15_minutes(signing_key):
    claims = decode(issue_access_token(make_user()), signing_key)

    assert claims["exp"] - claims["iat"] == 15 * 60
    assert abs(claims["iat"] - time.time()) < 5


def test_username_is_empty_until_chosen(signing_key):
    claims = decode(issue_access_token(make_user(username=None)), signing_key)

    assert claims["username"] == ""


def test_each_token_is_unique(signing_key):
    user = make_user()

    first, second = (decode(issue_access_token(user), signing_key) for _ in range(2))

    assert first["jti"] != second["jti"]


def test_header_names_algorithm_and_key():
    headers = [jwt.get_unverified_header(issue_access_token(make_user())) for _ in range(2)]

    assert headers[0]["alg"] == "RS256"
    assert headers[0]["kid"]
    assert headers[0]["kid"] == headers[1]["kid"]


def test_token_is_rejected_with_another_key():
    other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    with pytest.raises(jwt.InvalidSignatureError):
        decode(issue_access_token(make_user()), other_key)
