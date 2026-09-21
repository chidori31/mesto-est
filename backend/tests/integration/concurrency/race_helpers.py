"""Controlled overlap on real PostgreSQL connections; never emulate row locks."""

import asyncio
from uuid import uuid4

from sqlalchemy import select, text

from mesto_est.auth.actor import Actor
from mesto_est.models import AuditLog, NotificationOutbox
from mesto_est.participation.contracts import Action, Command, DomainError
from mesto_est.participation.service import ParticipationService


def command(world, action, user=0, target=None, key=None):
    return Command(
        Action(action), Actor(world.users[user]), target or world.session_id, key or uuid4()
    )


def execute(command_value):
    async def run(service):
        return await service.execute(command_value)

    return run


def expire(world):
    async def run(service):
        return await service.expire_offers(world.session_id)

    return run


class GateService(ParticipationService):
    def __init__(self, database, *, hold=False):
        super().__init__(database)
        self.hold = hold
        self.attempted = asyncio.Event()
        self.acquired = asyncio.Event()
        self.release = asyncio.Event()
        self.pid = None

    async def _lock(self, tx, session_id):
        self.pid = await tx.scalar(text("SELECT pg_backend_pid()"))
        self.attempted.set()
        result = await super()._lock(tx, session_id)
        self.acquired.set()
        if self.hold:
            await self.release.wait()
        return result


async def blocked_by(database, waiter_pid, holder_pid):
    """Return only when PostgreSQL confirms a real lock wait on the expected backend."""
    async with asyncio.timeout(1.5):
        async with database.session() as observer:
            observer_pid = await observer.scalar(text("SELECT pg_backend_pid()"))
            assert len({observer_pid, waiter_pid, holder_pid}) == 3
            while True:
                blockers = await observer.scalar(
                    text("SELECT pg_blocking_pids(:pid)"), {"pid": waiter_pid}
                )
                if holder_pid in blockers:
                    return


async def race(world, first, second):
    """Force first to hold the session row while second demonstrably waits for it."""
    leader = GateService(world.db, hold=True)
    follower = GateService(world.db)
    tasks = []
    try:
        tasks.append(asyncio.create_task(first(leader)))
        async with asyncio.timeout(2):
            await leader.acquired.wait()
        tasks.append(asyncio.create_task(second(follower)))
        async with asyncio.timeout(2):
            await follower.attempted.wait()
        await blocked_by(world.db, follower.pid, leader.pid)
        assert not follower.acquired.is_set()
        leader.release.set()
        async with asyncio.timeout(5):
            results = await asyncio.gather(*tasks, return_exceptions=True)
        for result in results:
            if isinstance(result, BaseException) and not isinstance(result, DomainError):
                raise result
        return results
    finally:
        leader.release.set()
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


def error(result, code):
    assert isinstance(result, DomainError)
    assert result.code == code


async def one_effect(world, event_type, aggregate_id, *, notification=False):
    async with world.db.session() as tx:
        audits = (
            await tx.scalars(
                select(AuditLog).where(
                    AuditLog.event_type == event_type, AuditLog.aggregate_id == aggregate_id
                )
            )
        ).all()
        assert len(audits) == 1
        if notification:
            outbox = (
                await tx.scalars(
                    select(NotificationOutbox).where(
                        NotificationOutbox.dedupe_key == f"{event_type}:{aggregate_id}"
                    )
                )
            ).all()
            assert len(outbox) == 1
