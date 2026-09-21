import asyncio

import pytest
from alembic import command
from sqlalchemy import inspect, text

from mesto_est.db import Database
from mesto_est.migrations import migration_config

pytestmark = pytest.mark.integration


def test_clean_upgrade_downgrade_clean_upgrade(settings):
    async def snapshot():
        db = Database(settings)
        try:
            async with db.engine.connect() as conn:
                return (
                    await conn.run_sync(lambda c: set(inspect(c).get_table_names())),
                    set(
                        await conn.scalars(
                            text("SELECT sequencename FROM pg_sequences WHERE schemaname='public'")
                        )
                    ),
                )
        finally:
            await db.close()

    config = migration_config()
    for _ in range(2):
        command.downgrade(config, "base")
        assert asyncio.run(snapshot()) == ({"alembic_version"}, set())
        command.upgrade(config, "head")
        command.upgrade(config, "head")
        tables, sequences = asyncio.run(snapshot())
        assert len(tables) == 16  # 15 application tables plus Alembic revision
        assert sequences == {"waitlist_entry_queue_seq_seq"}
        command.check(config)
