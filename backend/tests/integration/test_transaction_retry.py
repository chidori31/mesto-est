import asyncio
from contextlib import asynccontextmanager
from uuid import uuid4

import pytest
from domain_helpers import invariants, invoke, rows, waiting_offer
from sqlalchemy import event, select, text
from sqlalchemy.exc import DBAPIError

from mesto_est.auth.actor import Actor
from mesto_est.models import AuditLog, Booking, CommandReceipt, EventSession, NotificationOutbox
from mesto_est.participation.contracts import Action, Command, DomainError, Result
from mesto_est.participation.service import ParticipationService

pytestmark = pytest.mark.integration


def command(world, target, key=None, user=0, action=Action.BOOK_SESSION):
    return Command(action, Actor(world.users[user]), target, key or uuid4())


async def other_session(world):
    async with world.db.transaction() as tx:
        source = await tx.get(EventSession, world.session_id)
        other = EventSession(
            organization_id=source.organization_id,
            venue_id=source.venue_id,
            title="Other concurrent session",
            starts_at=source.starts_at,
            ends_at=source.ends_at,
            capacity=1,
            status="OPEN",
        )
        tx.add(other)
        await tx.flush()
        return other.id


async def test_cross_session_receipt_collision_returns_conflict_and_rolls_back_loser(world):
    """Removing targeted receipt retry produces IntegrityError rather than domain conflict."""
    barrier = asyncio.Barrier(2)
    pids = set()

    class Overlap(ParticipationService):
        async def _book(self, changes, target):
            pids.add(await changes.tx.scalar(text("SELECT pg_backend_pid()")))
            await barrier.wait()  # Both transactions have read the absent receipt.
            return await super()._book(changes, target)

    service = Overlap(world.db)
    key = uuid4()
    other = await other_session(world)
    async with asyncio.timeout(6):
        results = await asyncio.gather(
            service.execute(command(world, world.session_id, key)),
            service.execute(command(world, other, key)),
            return_exceptions=True,
        )
    assert len(pids) == 2
    assert sum(isinstance(r, Result) for r in results) == 1
    errors = [r for r in results if isinstance(r, Exception)]
    assert len(errors) == 1 and isinstance(errors[0], DomainError), type(errors[0]).__name__
    assert errors[0].code == "IDEMPOTENCY_CONFLICT"
    assert len(await rows(world, Booking)) == len(await rows(world, CommandReceipt)) == 1
    assert len(await rows(world, NotificationOutbox)) == 1
    assert len([r for r in await rows(world, AuditLog) if r.event_type == "booking_confirmed"]) == 1
    await invariants(world)


async def test_real_postgres_deadlock_retries_whole_transaction(world):
    """An external inverse-order writer forces 40P01; aborted effects must disappear."""
    other = await other_session(world)
    barrier = asyncio.Barrier(2)
    attempts = []
    states = []
    pids = set()

    def error(context):
        states.append(getattr(context.original_exception, "sqlstate", None))

    class InverseWriter(ParticipationService):
        def __init__(self, db, second):
            super().__init__(db)
            self.second = second
            self.first = True

        async def _book(self, changes, target):
            attempts.append(target.id)
            result = await super()._book(changes, target)
            await changes.tx.flush()  # Real writes before deadlock; rollback must remove them.
            if self.first:
                self.first = False
                pids.add(await changes.tx.scalar(text("SELECT pg_backend_pid()")))
                await changes.tx.execute(text("SET LOCAL deadlock_timeout = '100ms'"))
                await barrier.wait()
                await changes.tx.scalar(
                    select(EventSession).where(EventSession.id == self.second).with_for_update()
                )
            return result

    event.listen(world.db.engine.sync_engine, "handle_error", error)
    try:
        async with asyncio.timeout(6):
            results = await asyncio.gather(
                InverseWriter(world.db, other).execute(command(world, world.session_id)),
                InverseWriter(world.db, world.session_id).execute(command(world, other)),
                return_exceptions=True,
            )
    finally:
        event.remove(world.db.engine.sync_engine, "handle_error", error)
    assert states == ["40P01"]
    assert all(isinstance(result, Result) for result in results)
    assert len(pids) == 2 and len(attempts) == 3
    assert len({r.resource_id for r in results}) == 2
    assert len(await rows(world, Booking)) == len(await rows(world, CommandReceipt)) == 2
    assert len(await rows(world, NotificationOutbox)) == 2
    assert len([r for r in await rows(world, AuditLog) if r.event_type == "booking_confirmed"]) == 2
    await invariants(world)


@pytest.mark.parametrize(
    "sqlstate,expected_attempts",
    [("40001", 3), ("40P01", 3), ("55P03", 1), ("23514", 1), ("23505", 1), ("08006", 1)],
)
async def test_retry_is_bounded_and_does_not_retry_unrelated_database_errors(
    world, sqlstate, expected_attempts
):
    """Fault injection uses real PG transaction-aborting errors, not mocked exception types."""
    attempts = []

    class Aborting(ParticipationService):
        async def _book(self, changes, target):
            attempts.append(target.id)
            await super()._book(changes, target)
            await changes.tx.flush()
            await changes.tx.execute(
                text(
                    f"DO $$ BEGIN RAISE EXCEPTION 'test abort' USING ERRCODE = '{sqlstate}'; END $$"
                )
            )

    with pytest.raises(DBAPIError):
        await Aborting(world.db).execute(command(world, world.session_id))
    assert len(attempts) == expected_attempts
    for model in (Booking, CommandReceipt, AuditLog, NotificationOutbox):
        assert await rows(world, model) == []
    await invariants(world)


@pytest.mark.parametrize("operation", ["expire_offers", "complete_session"])
async def test_maintenance_retries_aborted_transaction(world, operation):
    attempts = []
    if operation == "complete_session":
        async with world.db.transaction() as tx:
            await tx.execute(
                text(
                    "UPDATE event_session SET starts_at=clock_timestamp()-interval '2 hours', "
                    "ends_at=clock_timestamp()-interval '1 hour'"
                )
            )

    class AbortOnce(ParticipationService):
        async def _lock(self, tx, session_id):
            result = await super()._lock(tx, session_id)
            attempts.append(session_id)
            if len(attempts) == 1:
                await tx.execute(
                    text("DO $$ BEGIN RAISE EXCEPTION 'test abort' USING ERRCODE='40001'; END $$")
                )
            return result

    await getattr(AbortOnce(world.db), operation)(world.session_id)
    assert len(attempts) == 2
    events = await rows(world, EventSession)
    assert events[0].status == ("COMPLETED" if operation == "complete_session" else "OPEN")
    await invariants(world)


async def test_network_loss_after_accept_commit_replays_current_booking(world):
    """Drop the response AFTER a real commit, then retry the immutable command."""
    _, _, offer = await waiting_offer(world)
    accept = command(world, offer.id, user=1, action=Action.ACCEPT_OFFER)

    class LostResponseDatabase:
        @asynccontextmanager
        async def transaction(self):
            async with world.db.transaction() as tx:
                yield tx
            raise ConnectionError("Simulated response loss after commit")

    with pytest.raises(ConnectionError):
        await ParticipationService(LostResponseDatabase()).execute(accept)
    before = {
        m: len(await rows(world, m))
        for m in (Booking, CommandReceipt, AuditLog, NotificationOutbox)
    }
    replay = await ParticipationService(world.db).execute(accept)
    assert replay.status == "CONFIRMED" and not replay.created
    assert {m: len(await rows(world, m)) for m in before} == before
    assert len([b for b in await rows(world, Booking) if b.source_offer_id == offer.id]) == 1
    await invoke(world, "cancel_booking", user=1, target=replay.resource_id)
    replay = await ParticipationService(world.db).execute(accept)
    assert replay.status == "CANCELLED"
    await invariants(world)
