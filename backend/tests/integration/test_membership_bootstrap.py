import pytest
from domain_helpers import rows

from mesto_est.models import MaxUser, OrganizerMembership


async def test_trusted_bootstrap_grant_revoke_and_retry(world):
    from mesto_est.organizations.membership import set_membership

    await set_membership(world.db, world.org_id, 90001, True)
    await set_membership(world.db, world.org_id, 90001, True)
    user = next(u for u in await rows(world, MaxUser) if u.max_user_id == 90001)
    members = [m for m in await rows(world, OrganizerMembership) if m.user_id == user.id]
    assert len(members) == 1 and members[0].active and members[0].role == "COORDINATOR"
    await set_membership(world.db, world.org_id, 90001, False)
    revoked = next(m for m in await rows(world, OrganizerMembership) if m.user_id == user.id)
    assert not revoked.active
    await set_membership(world.db, world.org_id, 90001, True)
    reactivated = next(m for m in await rows(world, OrganizerMembership) if m.user_id == user.id)
    assert reactivated.active and reactivated.updated_at > revoked.updated_at


async def test_bootstrap_requires_existing_organization(world):
    from uuid import uuid4

    from mesto_est.organizations.membership import set_membership

    with pytest.raises(ValueError):
        await set_membership(world.db, uuid4(), 90001, True)
    assert len(await rows(world, MaxUser)) == 4


async def test_revoke_waits_for_mutation_without_user_fk_deadlock(world):
    import asyncio
    from contextlib import asynccontextmanager
    from uuid import uuid4

    from sqlalchemy import text

    from mesto_est.auth.actor import Actor
    from mesto_est.auth.permissions import require_coordinator
    from mesto_est.models import AuditLog
    from mesto_est.organizations.membership import set_membership

    started = asyncio.Event()

    class ObservedDB:
        pid = None

        @asynccontextmanager
        async def transaction(self):
            async with world.db.transaction() as tx:
                self.pid = await tx.scalar(text("SELECT pg_backend_pid()"))
                started.set()
                yield tx

    observed = ObservedDB()
    task = None
    try:
        async with world.db.transaction() as tx:
            holder = await tx.scalar(text("SELECT pg_backend_pid()"))
            await require_coordinator(tx, Actor(world.users[3]), world.org_id)
            task = asyncio.create_task(set_membership(observed, world.org_id, 4, False))
            await started.wait()
            async with asyncio.timeout(2):
                async with world.db.session() as observer:
                    while holder not in await observer.scalar(
                        text("SELECT pg_blocking_pids(:pid)"), {"pid": observed.pid}
                    ):
                        pass  # Each PostgreSQL query yields; observe a real external lock.
            tx.add(
                AuditLog(
                    event_type="test_coordinator_write",
                    aggregate_id=world.session_id,
                    actor_id=world.users[3],
                    correlation_id=uuid4(),
                    details={},
                )
            )
            async with asyncio.timeout(3):
                await tx.flush()
        await asyncio.wait_for(task, 3)
        assert not (await rows(world, OrganizerMembership))[0].active
    finally:
        if task and not task.done():
            task.cancel()
        if task:
            await asyncio.gather(task, return_exceptions=True)
