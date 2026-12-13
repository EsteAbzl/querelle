"""Développement uniquement : crée les comptes de démo alice et bob.

docker compose exec auth python -m app.seed

Idempotent : id fixes (querelle_common.demo, les mêmes que le seed de chat) et
ON CONFLICT DO NOTHING. On s'y connecte ensuite par POST /api/auth/demo/login
{"username": "alice"}, avec AUTH_DEMO_LOGIN=true.
"""

import asyncio
import sys

from querelle_common.demo import DEMO_USERS
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import DBAPIError, OperationalError, ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User


class UsernameTaken(Exception):
    """Un autre compte porte déjà le pseudo d'un compte de démo."""


async def seed(session: AsyncSession) -> list[str]:
    """Crée les comptes manquants, puis valide. Renvoie les pseudos créés."""
    rows = [
        {"id": user.id, "google_sub": user.google_sub, "username": user.username}
        for user in DEMO_USERS
    ]
    created = await session.scalars(
        insert(User).values(rows).on_conflict_do_nothing().returning(User.username)
    )
    created = list(created)
    # Rien inséré à cause d'un pseudo déjà pris par un autre compte : chat pointerait
    # vers un compte que demo/login ne trouve pas.
    for user in DEMO_USERS:
        existing = await session.get(User, user.id)
        if existing is None or existing.google_sub != user.google_sub:
            await session.rollback()
            raise UsernameTaken(user.username)
    await session.commit()
    return created


async def main() -> int:
    # Import ici : app.db lit la configuration (mot de passe de la base).
    from app.db import engine, session_factory

    try:
        async with session_factory() as session:
            created = await seed(session)
    except UsernameTaken as error:
        print(
            f"Le pseudo {error} est déjà pris par un autre compte : "
            "repartir d'une base vide (docker compose down -v).",
            file=sys.stderr,
        )
        return 1
    except ProgrammingError as error:
        print(
            f"Tables absentes ({error.orig}) : démarrer auth d'abord, "
            "les migrations s'appliquent au démarrage.",
            file=sys.stderr,
        )
        return 1
    except (OperationalError, DBAPIError, OSError) as error:
        print(f"Base auth injoignable : {error}", file=sys.stderr)
        return 1
    finally:
        await engine.dispose()
    for user in DEMO_USERS:
        print(f"{user.username:<6} {user.id}")
    print(f"Ajouté : {', '.join(created)}." if created else "Déjà présent : rien ajouté.")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
