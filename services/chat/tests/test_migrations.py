import asyncio

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import settings

TEST_URL = settings.database_url.set(database="chat_test_db")


def run_on_test_db(function):
    async def run():
        engine = create_async_engine(TEST_URL)
        async with engine.begin() as connection:
            result = await connection.run_sync(function)
        await engine.dispose()
        return result

    return asyncio.run(run())


def empty_database(connection):
    connection.execute(text("DROP SCHEMA public CASCADE"))
    connection.execute(text("CREATE SCHEMA public"))


def tables():
    return set(run_on_test_db(lambda connection: inspect(connection).get_table_names()))


@pytest.fixture
def alembic():
    """Alembic branché sur chat_test_db, entièrement vidée."""
    run_on_test_db(empty_database)
    config = Config("alembic.ini")
    config.attributes["database_url"] = TEST_URL
    return config


def test_upgrade_creates_tables(alembic):
    command.upgrade(alembic, "head")

    assert tables() == {
        "servers",
        "memberships",
        "invites",
        "channels",
        "messages",
        "alembic_version",
    }


def test_migrations_match_models(alembic):
    command.upgrade(alembic, "head")

    command.check(alembic)  # lève une erreur si un modèle a changé sans migration


def test_downgrade_removes_tables(alembic):
    command.upgrade(alembic, "head")
    command.downgrade(alembic, "base")

    assert tables() == {"alembic_version"}
