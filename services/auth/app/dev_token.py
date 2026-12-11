"""Développement uniquement : affiche un access token, sans connexion ni compte.

uv run python -m app.dev_token --username raph
"""

import argparse
from uuid import UUID, uuid4

from app.models import User
from app.tokens import issue_access_token


def main(args=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--user-id", type=UUID, default=uuid4(), help="aléatoire par défaut")
    parser.add_argument("--username", default="dev")
    options = parser.parse_args(args)
    print(issue_access_token(User(id=options.user_id, username=options.username)))


if __name__ == "__main__":
    main()
