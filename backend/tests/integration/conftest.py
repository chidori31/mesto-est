import os
from datetime import timedelta
from types import SimpleNamespace

import pytest
from alembic import command
from sqlalchemy import func, select, text
from sqlalchemy.engine import make_url

from mesto_est.db import Database
from mesto_est.migrations import migration_config
from mesto_est.settings import Settings


@pytest.fixture
def settings(monkeypatch):
    url = os.environ.get("TEST_DATABASE_URL")
    if not url or not (make_url(url).database or "").endswith("_test"):
        pytest.fail("Supply a disposable TEST_DATABASE_URL with database name ending in _test")
    monkeypatch.setenv("DATABASE_URL", url)
    command.upgrade(migration_config(), "head")
    return Settings(_env_file=None)


@pytest.fixture
async def connection(settings):
    database = Database(settings)
    try:
        async with database.engine.connect() as conn:
            transaction = await conn.begin()
            try:
                yield conn
            finally:
                await transaction.rollback()
    finally:
        await database.close()


@pytest.fixture
async def world(settings):
    """Committed scenario, fresh sessions for every command/assertion. Dedicated test DB only."""
    from mesto_est import models
    from mesto_est.db import Base

    db = Database(settings)
    names = ", ".join('"' + name + '"' for name in Base.metadata.tables)

    async def clean():
        async with db.transaction() as tx:
            await tx.execute(text(f"TRUNCATE TABLE {names} RESTART IDENTITY"))

    await clean()
    try:
        async with db.transaction() as tx:
            now = await tx.scalar(select(func.clock_timestamp()))
            org = models.Organization(name="M3 scenario")
            users = [models.MaxUser(max_user_id=i) for i in range(1, 5)]
            tx.add_all([org, *users])
            await tx.flush()
            venue = models.Venue(organization_id=org.id, name="Hall", address="Test")
            tx.add(venue)
            await tx.flush()
            session = models.EventSession(
                organization_id=org.id,
                venue_id=venue.id,
                title="Class",
                capacity=1,
                starts_at=now + timedelta(days=1),
                ends_at=now + timedelta(days=1, hours=1),
                status="OPEN",
            )
            tx.add_all(
                [session, models.OrganizerMembership(organization_id=org.id, user_id=users[3].id)]
            )
            await tx.flush()
        yield SimpleNamespace(
            db=db, session_id=session.id, org_id=org.id, users=[user.id for user in users]
        )
    finally:
        await clean()
        await db.close()
