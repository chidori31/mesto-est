import asyncio

import pytest
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import inspect, text

from mesto_est.db import Base, Database
from mesto_est.main import create_app
from mesto_est.migrations import expected_heads, migration_config

pytestmark = pytest.mark.integration


def test_migrations_and_schema_readiness(settings):
    """Only run against an explicitly supplied disposable database."""
    config = migration_config()
    command.downgrade(config, "base")
    try:
        with TestClient(create_app(settings)) as client:
            assert client.get("/health").status_code == 200
            assert client.get("/ready").status_code == 503
            command.upgrade(config, "head")
            command.upgrade(config, "head")
            assert client.get("/ready").json() == {"status": "ready"}
            command.check(config)
    finally:
        command.upgrade(config, "head")


async def test_connection_sessions_isolation_and_current_metadata(settings):
    database = Database(settings)
    try:
        async with database.session() as first, database.session() as second:
            assert first is not second
            assert await first.scalar(text("SELECT 1")) == 1
            assert await first.scalar(text("SHOW transaction_isolation")) == "read committed"
            assert await first.scalar(text("SHOW timezone")) == "UTC"
        async with database.engine.connect() as connection:
            tables = await connection.run_sync(lambda conn: inspect(conn).get_table_names())
            assert set(tables) == set(Base.metadata.tables) | {"alembic_version"}
        assert len(Base.metadata.tables) == 15
    finally:
        await database.close()


async def test_transaction_commit_rollback_and_session_close(settings):
    database = Database(settings)
    # A temporary table stays on one physical connection; pool_size is not used for correctness.
    try:
        async with database.engine.connect() as connection:
            await connection.execute(text("CREATE TEMP TABLE m1_probe (value integer)"))
            await connection.commit()
            from sqlalchemy.ext.asyncio import async_sessionmaker

            database.sessions = async_sessionmaker(connection, expire_on_commit=False)
            async with database.transaction() as session:
                await session.execute(text("INSERT INTO m1_probe VALUES (1)"))
            with pytest.raises(RuntimeError, match="rollback probe"):
                async with database.transaction() as session:
                    await session.execute(text("INSERT INTO m1_probe VALUES (2)"))
                    raise RuntimeError("rollback probe")
            async with database.session() as session:
                await session.execute(text("INSERT INTO m1_probe VALUES (3)"))
            async with database.session() as session:
                assert (await session.scalars(text("SELECT value FROM m1_probe"))).all() == [1]
            await connection.execute(text("DROP TABLE m1_probe"))
            await connection.commit()
    finally:
        await database.close()


def test_wrong_schema_version_is_not_ready(settings):
    command.upgrade(migration_config(), "head")

    async def replace_revision(revision):
        database = Database(settings)
        try:
            async with database.transaction() as session:
                await session.execute(
                    text("UPDATE alembic_version SET version_num=:v"), {"v": revision}
                )
        finally:
            await database.close()

    asyncio.run(replace_revision("unknown_revision"))
    try:
        with TestClient(create_app(settings)) as client:
            assert client.get("/ready").status_code == 503
    finally:
        asyncio.run(replace_revision(next(iter(expected_heads()))))
