"""Développement uniquement : crée un serveur « Demo » prêt à l'emploi.

docker compose exec chat python -m app.seed

Idempotent : chaque ligne a un id fixe et s'insère avec ON CONFLICT DO NOTHING,
dans une seule transaction. Une seconde exécution n'ajoute rien ; elle recrée
seulement ce qui a été supprimé depuis (membre exclu, serveur supprimé…).
Écrit directement en base, sans publier d'événement : personne n'est abonné.
"""

import asyncio
import hashlib
import sys
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from querelle_common.demo import ALICE, BOB
from sqlalchemy import Table
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import DBAPIError, OperationalError, ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession

from app.membership import Role
from app.models import Channel, Invite, Membership, Message, Server

# Les comptes viennent du seed d'auth : mêmes id (querelle_common.demo).
ALICE_ID = ALICE.id
BOB_ID = BOB.id
SERVER_ID = UUID("00000000-0000-7000-8000-000000000de0")
INVITE_CODE = "DEMOCODE"

# Dates fixes : les mêmes à chaque exécution.
SEEDED_AT = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
INVITE_EXPIRES_AT = datetime(2099, 12, 31, tzinfo=UTC)

USERS = [(ALICE.id, ALICE.username, Role.ADMIN), (BOB.id, BOB.username, Role.USER)]
# Plus d'une page (50) dans general : « charger les plus anciens » a de quoi faire.
CHANNELS = {"general": 75, "random": 10, "dev": 0}

LONG_MESSAGE = ("Un message très long pour tester le retour à la ligne. " * 40)[:2000]
MULTILINE_MESSAGE = "Ordre du jour :\n- le front\n- le temps réel\n- la démo"


def uuid7(at: datetime, name: str) -> UUID:
    """UUIDv7 déterministe : l'horodatage de `at`, le reste dérivé de `name`.

    L'historique et le front trient les messages par id : les id doivent suivre
    les dates, comme ceux de uuidv7() dans PostgreSQL.
    """
    millis = int(at.timestamp() * 1000)
    rand = int.from_bytes(hashlib.sha256(name.encode()).digest()[:10])
    value = (millis & (2**48 - 1)) << 80
    value |= 0x7 << 76  # version 7
    value |= (rand >> 68) << 64  # 12 bits
    value |= 0b10 << 62  # variante RFC 9562
    value |= rand & (2**62 - 1)
    return UUID(int=value)


def channel_created_at(name: str) -> datetime:
    """Une seconde d'écart : la liste est triée par date, general en premier."""
    return SEEDED_AT + timedelta(seconds=list(CHANNELS).index(name))


def channel_id(name: str) -> UUID:
    return uuid7(channel_created_at(name), f"channel-{name}")


def message_content(channel: str, index: int) -> str:
    if channel == "general" and index == 10:
        return MULTILINE_MESSAGE
    if channel == "general" and index == 20:
        return LONG_MESSAGE
    return f"Message {index} dans #{channel}"


def demo_rows() -> dict[type, list[dict]]:
    """Toutes les lignes du jeu de démo, par table."""
    messages = []
    for name, count in CHANNELS.items():
        for index in range(1, count + 1):
            at = SEEDED_AT + timedelta(minutes=index)
            author_id, author_username, _ = USERS[index % len(USERS)]
            messages.append(
                {
                    "id": uuid7(at, f"message-{name}-{index}"),
                    "server_id": SERVER_ID,
                    "channel_id": channel_id(name),
                    "author_id": author_id,
                    "author_username": author_username,
                    "content": message_content(name, index),
                    "created_at": at,
                }
            )
    return {
        Server: [{"id": SERVER_ID, "name": "Demo", "created_at": SEEDED_AT}],
        Membership: [
            {
                "server_id": SERVER_ID,
                "user_id": user_id,
                "username": username,
                "role": role.value,
                "joined_at": SEEDED_AT,
            }
            for user_id, username, role in USERS
        ],
        Channel: [
            {
                "id": channel_id(name),
                "server_id": SERVER_ID,
                "name": name,
                "created_at": channel_created_at(name),
            }
            for name in CHANNELS
        ],
        Invite: [
            {
                "id": uuid7(SEEDED_AT, "invite"),
                "server_id": SERVER_ID,
                "code": INVITE_CODE,
                "created_by": ALICE_ID,
                "created_at": SEEDED_AT,
                "expires_at": INVITE_EXPIRES_AT,
            }
        ],
        Message: messages,
    }


@dataclass
class SeedResult:
    """Nombre de lignes ajoutées par table (0 partout : rien à faire)."""

    created: dict[str, int]

    @property
    def nothing_new(self) -> bool:
        return not any(self.created.values())


async def seed(session: AsyncSession) -> SeedResult:
    """Insère ce qui manque, dans l'ordre des clés étrangères, puis valide."""
    created = {}
    for model, rows in demo_rows().items():
        table: Table = model.__table__
        statement = (
            pg_insert(table).values(rows).on_conflict_do_nothing().returning(table.c[0])
        )
        result = await session.execute(statement)
        created[table.name] = len(result.all())
    await session.commit()
    return SeedResult(created)


def summary(result: SeedResult) -> str:
    lines = [
        f"Serveur Demo   {SERVER_ID}   invitation : {INVITE_CODE}",
        *(
            f"{username:<6} {user_id}   {role.value}"
            for user_id, username, role in USERS
        ),
        ", ".join(f"#{name} {count} messages" for name, count in CHANNELS.items()),
    ]
    if result.nothing_new:
        lines.append("Déjà présent : rien ajouté.")
    else:
        added = ", ".join(f"{n} {table}" for table, n in result.created.items() if n)
        lines.append(f"Ajouté : {added}.")
    lines += [
        "",
        "Se connecter en tant qu'alice ou bob (comptes créés par le seed d'auth) : dans la",
        "console du navigateur (front lancé avec npm run dev), puis recharger la page :",
        *(
            f"  await (await import('/src/api/auth.ts')).demoLogin('{username}')"
            for _, username, _ in USERS
        ),
    ]
    return "\n".join(lines)


async def main() -> int:
    # Import ici : app.db lit la configuration (mot de passe de la base).
    from app.db import engine, session_factory

    try:
        async with session_factory() as session:
            result = await seed(session)
    except ProgrammingError as error:
        print(
            f"Tables absentes ({error.orig}) : démarrer chat d'abord, "
            "les migrations s'appliquent au démarrage.",
            file=sys.stderr,
        )
        return 1
    except (OperationalError, DBAPIError, OSError) as error:
        print(f"Base chat injoignable : {error}", file=sys.stderr)
        return 1
    finally:
        await engine.dispose()
    print(summary(result))
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
