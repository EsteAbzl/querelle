from uuid import UUID, uuid4

import jwt
import pytest

from app.dev_token import main


def run(capsys, signing_key, *args):
    main(args)
    return jwt.decode(
        capsys.readouterr().out.strip(),  # rien d'autre que le token sur la sortie
        signing_key.public_key(),
        algorithms=["RS256"],
        audience="querelle",
        issuer="querelle-auth",
    )


def test_token_for_a_chosen_user(capsys, signing_key):
    user_id = uuid4()

    claims = run(capsys, signing_key, "--user-id", str(user_id), "--username", "raph")

    assert claims["sub"] == str(user_id)
    assert claims["username"] == "raph"


def test_token_for_a_random_user_by_default(capsys, signing_key):
    claims = run(capsys, signing_key)

    assert UUID(claims["sub"])
    assert claims["username"] == "dev"


def test_invalid_user_id_is_refused(capsys, signing_key):
    with pytest.raises(SystemExit):
        run(capsys, signing_key, "--user-id", "pas-un-uuid")
