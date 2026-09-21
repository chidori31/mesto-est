import asyncio

from alembic import context

from mesto_est import models  # noqa: F401 -- registers every table in Base.metadata
from mesto_est.db import Base, Database
from mesto_est.settings import Settings

target_metadata = Base.metadata


def run_sync(connection):
    context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


async def run_online():
    database = Database(Settings(), pooled=False)
    try:
        async with database.engine.connect() as connection:
            await connection.run_sync(run_sync)
    finally:
        await database.close()


if context.is_offline_mode():
    context.configure(
        dialect_name="postgresql",
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    asyncio.run(run_online())
