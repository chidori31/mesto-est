import asyncio
from contextlib import asynccontextmanager
from datetime import timedelta
from uuid import uuid4

import pytest
from domain_helpers import change, invariants, invoke, rows, waiting_offer
from sqlalchemy import select, text

from mesto_est.integrations.max.client import MaxApiError
from mesto_est.models import Booking, NotificationOutbox, Offer

pytestmark = pytest.mark.integration


class Transport:
    def __init__(self, error=None):
        self.error = error
        self.sent = []

    async def send(self, user_id, card):
        self.sent.append((user_id, card))
        if self.error:
            raise self.error
        return "delivered-mid"

    async def answer(self, callback_id, card):
        return await self.send(callback_id, card)


def worker(world, transport=None, **kwargs):
    from mesto_est.messaging.worker import Worker

    return Worker(world.db, transport or Transport(), **kwargs)


async def test_business_and_outbox_rollback_together(world, monkeypatch):
    from mesto_est.participation.allocation import Changes

    original = Changes.record

    def broken(self, *args, **kwargs):
        original(self, *args, **kwargs)
        raise RuntimeError("controlled-abort")

    monkeypatch.setattr(Changes, "record", broken)
    with pytest.raises(RuntimeError, match="controlled-abort"):
        await invoke(world, "book_session")
    assert not await rows(world, Booking)
    assert not await rows(world, NotificationOutbox)


async def test_successful_delivery_keeps_committed_booking(world):
    await invoke(world, "book_session")
    sender = Transport()
    assert await worker(world, sender).deliver_one()
    record = (await rows(world, NotificationOutbox))[0]
    assert record.status == "SENT" and record.attempts == 1
    assert record.external_message_id == "delivered-mid" and record.claim_token is None
    assert (await rows(world, Booking))[0].status == "CONFIRMED"
    assert len(sender.sent) == 1


@pytest.mark.parametrize(
    "error",
    [
        MaxApiError("MAX_TRANSPORT_ERROR", retryable=True),
        MaxApiError("MAX_HTTP_ERROR", retryable=True, status=503),
        MaxApiError("MAX_HTTP_ERROR", retryable=True, status=429),
    ],
)
async def test_temporary_failure_persists_delay_then_retry_succeeds(world, error):
    await invoke(world, "book_session")
    sender = Transport(error)
    first = worker(world, sender)
    await first.deliver_one()
    record = (await rows(world, NotificationOutbox))[0]
    assert record.status == "PENDING" and record.attempts == 1
    assert record.next_attempt_at > record.updated_at
    assert record.last_error_code == error.code
    assert not await first.deliver_one()
    await change(
        world,
        "UPDATE notification_outbox SET next_attempt_at=clock_timestamp()-interval '1 second'",
    )
    sender.error = None
    await worker(world, sender).deliver_one()  # new instance, persisted retry state
    assert (await rows(world, NotificationOutbox))[0].status == "SENT"
    assert len(await rows(world, Booking)) == 1


@pytest.mark.parametrize("status", [400, 401, 403, 404, 405, 422])
async def test_arbitrary_4xx_is_permanent_without_retry(world, status):
    await invoke(world, "book_session")
    sender = Transport(MaxApiError("MAX_HTTP_ERROR", status=status))
    w = worker(world, sender)
    await w.deliver_one()
    assert (await rows(world, NotificationOutbox))[0].status == "FAILED"
    assert not await w.deliver_one()
    assert len(sender.sent) == 1 and len(await rows(world, Booking)) == 1


async def test_two_workers_claim_different_rows_and_skip_locked(world):
    from mesto_est.messaging.queue import QueueStore

    await invoke(world, "book_session")
    queue = QueueStore(world.db)
    async with world.db.transaction() as tx:
        record = await tx.scalar(select(NotificationOutbox).with_for_update())
        async with asyncio.timeout(1):
            assert await queue.claim(NotificationOutbox) is None
        record_id = record.id
    barrier = asyncio.Barrier(2)

    async def claim():
        await barrier.wait()
        return await QueueStore(world.db).claim(NotificationOutbox)

    results = await asyncio.gather(claim(), claim())
    claims = [c for c in results if c]
    assert len(claims) == 1 and claims[0].id == record_id


async def test_two_uncommitted_claims_skip_locked_and_claim_distinct_rows(world):
    """The first claim stays uncommitted while a separate backend claims the next row."""
    from mesto_est.messaging.queue import QueueStore

    await invoke(world, "book_session")
    first_row = (await rows(world, NotificationOutbox))[0]
    async with world.db.transaction() as tx:
        second_row = NotificationOutbox(
            kind="booking_confirmed",
            aggregate_id=first_row.aggregate_id,
            recipient_user_id=world.users[0],
            dedupe_key="claim-race-second",
            next_attempt_at=first_row.next_attempt_at + timedelta(microseconds=1),
        )
        tx.add(second_row)
        await tx.flush()
        second_id = second_row.id

    class ClaimDatabase:
        def __init__(self, *, hold=False):
            self.hold = hold
            self.pid = None
            self.precommit = asyncio.Event()
            self.release = asyncio.Event()

        @asynccontextmanager
        async def transaction(self):
            async with world.db.transaction() as tx:
                self.pid = await tx.scalar(text("SELECT pg_backend_pid()"))
                yield tx
                await tx.flush()
                self.precommit.set()
                if self.hold:
                    await self.release.wait()

    leader_db, follower_db = ClaimDatabase(hold=True), ClaimDatabase()
    leader = asyncio.create_task(QueueStore(leader_db).claim(NotificationOutbox))
    try:
        async with asyncio.timeout(2):
            await leader_db.precommit.wait()
        async with asyncio.timeout(1):
            follower = await QueueStore(follower_db).claim(NotificationOutbox)
        assert leader_db.pid != follower_db.pid
        assert not leader.done() and not leader_db.release.is_set()
        assert follower.id == second_id and follower.attempts == 1
        # An independent reader still sees the first row PENDING until its claim commits.
        persisted = {row.id: row for row in await rows(world, NotificationOutbox)}
        assert persisted[first_row.id].status == "PENDING"
        assert persisted[second_id].status == "PROCESSING"
        leader_db.release.set()
        first_claim = await asyncio.wait_for(leader, 2)
        assert first_claim.id == first_row.id and first_claim.attempts == 1
        assert first_claim.token != follower.token
        persisted = await rows(world, NotificationOutbox)
        assert all(row.status == "PROCESSING" and row.attempts == 1 for row in persisted)
    finally:
        leader_db.release.set()
        if not leader.done():
            leader.cancel()
        await asyncio.gather(leader, return_exceptions=True)


async def test_crash_after_claim_reclaimed_and_stale_token_cannot_finish(world):
    from mesto_est.messaging.queue import QueueStore

    await invoke(world, "book_session")
    q = QueueStore(world.db)
    old = await q.claim(NotificationOutbox)
    assert not await q.claim(NotificationOutbox)
    await change(
        world, "UPDATE notification_outbox SET lease_until=clock_timestamp()-interval '1 second'"
    )
    fresh = await QueueStore(world.db).claim(NotificationOutbox)
    assert fresh.token != old.token and fresh.attempts == 2
    assert not await q.finish(NotificationOutbox, old, "SENT", mid="stale")
    assert await q.finish(NotificationOutbox, fresh, "SENT", mid="fresh")
    assert (await rows(world, NotificationOutbox))[0].external_message_id == "fresh"


async def test_crash_after_send_duplicates_message_but_not_business(world):
    from mesto_est.messaging.queue import QueueStore

    await invoke(world, "book_session")
    sender = Transport()
    q = QueueStore(world.db)
    old = await q.claim(NotificationOutbox)
    await worker(world, sender).send_claim(old)  # successful network; crash before finish
    await change(
        world, "UPDATE notification_outbox SET lease_until=clock_timestamp()-interval '1 second'"
    )
    await worker(world, sender).deliver_one()
    assert len(sender.sent) == 2
    assert sender.sent[0][1].buttons == sender.sent[1][1].buttons  # retry preserves command keys
    assert (await rows(world, NotificationOutbox))[0].status == "SENT"
    assert len(await rows(world, Booking)) == 1
    await invariants(world)


async def test_max_attempts_includes_abandoned_claim(world):
    from mesto_est.messaging.queue import Exhausted, QueueStore

    await invoke(world, "book_session")
    await change(world, "UPDATE notification_outbox SET attempts=7")
    await QueueStore(world.db).claim(NotificationOutbox)
    await change(
        world, "UPDATE notification_outbox SET lease_until=clock_timestamp()-interval '1 second'"
    )
    assert isinstance(await QueueStore(world.db).claim(NotificationOutbox), Exhausted)
    record = (await rows(world, NotificationOutbox))[0]
    assert record.attempts == 8 and record.status == "FAILED"


async def test_expiration_creates_next_fifo_offer_and_notifications_once(world):
    _, _, offer = await waiting_offer(world)
    await invoke(world, "join_waitlist", user=2)
    await change(
        world,
        "UPDATE offer SET created_at=clock_timestamp()-interval '2 seconds', "
        "expires_at=clock_timestamp()-interval '1 second' WHERE id=:id",
        id=offer.id,
    )
    await asyncio.gather(worker(world).expire_batch(), worker(world).expire_batch())
    offers = await rows(world, Offer)
    assert next(o for o in offers if o.id == offer.id).status == "EXPIRED"
    active = [o for o in offers if o.status == "ACTIVE"]
    assert len(active) == 1 and active[0].user_id == world.users[2]
    assert (
        len(
            [
                n
                for n in await rows(world, NotificationOutbox)
                if n.kind == "offer_expired" and n.aggregate_id == offer.id
            ]
        )
        == 1
    )
    assert not [b for b in await rows(world, Booking) if b.status == "CONFIRMED"]
    await invariants(world)


async def test_inflight_delivery_excludes_second_worker_without_holding_db_lock(world):
    await invoke(world, "book_session")
    entered, release = asyncio.Event(), asyncio.Event()
    transport = Transport()
    original = transport.send

    async def send(user, card):
        entered.set()
        await release.wait()
        return await original(user, card)

    transport.send = send
    task = asyncio.create_task(worker(world, transport).deliver_one())
    try:
        async with asyncio.timeout(2):
            await entered.wait()
        assert not await worker(world, transport).deliver_one()
        async with world.db.transaction() as tx:
            await tx.execute(text("SELECT id FROM notification_outbox FOR UPDATE NOWAIT"))
        release.set()
        await task
        assert len(transport.sent) == 1
    finally:
        release.set()
        await asyncio.gather(task, return_exceptions=True)


async def test_worker_expiration_races_accept_on_real_session_lock(world):
    from concurrency.race_helpers import GateService, blocked_by, command

    from mesto_est.participation.contracts import DomainError

    _, _, offer = await waiting_offer(world)
    await invoke(world, "join_waitlist", user=2)
    await change(
        world,
        "UPDATE offer SET created_at=clock_timestamp()-interval '2 seconds', "
        "expires_at=clock_timestamp()-interval '1 second' WHERE id=:id",
        id=offer.id,
    )
    w = worker(world)
    w.service = GateService(world.db, hold=True)
    accept = GateService(world.db)
    first = asyncio.create_task(w.expire_batch())
    second = None
    try:
        async with asyncio.timeout(2):
            await w.service.acquired.wait()
        second = asyncio.create_task(
            accept.execute(command(world, "accept_offer", user=1, target=offer.id))
        )
        async with asyncio.timeout(2):
            await accept.attempted.wait()
        await blocked_by(world.db, accept.pid, w.service.pid)
        w.service.release.set()
        await first
        with pytest.raises(DomainError) as error:
            await second
        assert error.value.code == "OFFER_EXPIRED"
        assert not [b for b in await rows(world, Booking) if b.source_offer_id == offer.id]
        await invariants(world)
    finally:
        w.service.release.set()
        await asyncio.gather(*[t for t in (first, second) if t], return_exceptions=True)


async def test_poison_record_does_not_block_following_notifications(world):
    await invoke(world, "book_session")
    async with world.db.transaction() as tx:
        tx.add(
            NotificationOutbox(
                kind="unknown",
                aggregate_id=uuid4(),
                recipient_user_id=world.users[0],
                dedupe_key="poison",
            )
        )
    w = worker(world)
    await w.deliver_one()
    await w.deliver_one()
    records = await rows(world, NotificationOutbox)
    assert next(n for n in records if n.kind == "unknown").status == "FAILED"
    assert next(n for n in records if n.kind == "booking_confirmed").status == "SENT"


async def test_exhausted_claim_counts_as_progress_and_batch_reaches_healthy_row(world):
    await invoke(world, "book_session")
    async with world.db.transaction() as tx:
        tx.add(
            NotificationOutbox(
                kind="unknown",
                aggregate_id=uuid4(),
                recipient_user_id=world.users[0],
                dedupe_key="exhausted",
                attempts=8,
            )
        )
    await change(
        world,
        "UPDATE notification_outbox SET next_attempt_at=clock_timestamp()-interval '1 day' "
        "WHERE kind='unknown'",
    )
    await worker(world).tick()
    records = await rows(world, NotificationOutbox)
    assert next(n for n in records if n.kind == "unknown").status == "FAILED"
    assert next(n for n in records if n.kind == "booking_confirmed").status == "SENT"


async def test_last_temporary_failure_is_failed_and_stale_offer_is_suppressed(world):
    _, _, offer = await waiting_offer(world)
    await invoke(world, "decline_offer", user=1, target=offer.id)
    notifications = await rows(world, NotificationOutbox)
    stale = next(n for n in notifications if n.kind == "offer_created")
    sender = Transport(MaxApiError("MAX_HTTP_ERROR", retryable=True, status=503))
    w = worker(world, sender)
    await w.deliver_one(record_id=stale.id)
    assert (
        next(n for n in await rows(world, NotificationOutbox) if n.id == stale.id).status
        == "SUPPRESSED"
    )
    assert not sender.sent
    current = next(n for n in notifications if n.kind == "offer_declined")
    await change(world, "UPDATE notification_outbox SET attempts=7 WHERE id=:id", id=current.id)
    await w.deliver_one(record_id=current.id)
    failed = next(n for n in await rows(world, NotificationOutbox) if n.id == current.id)
    assert failed.status == "FAILED" and failed.attempts == 8
    await invariants(world)


async def test_worker_payload_and_rate_gate_constraints_really_exist(world):
    from sqlalchemy.exc import IntegrityError

    await invoke(world, "book_session")
    async with world.db.transaction() as tx:
        with pytest.raises(IntegrityError) as error:
            async with tx.begin_nested():
                await tx.execute(text("UPDATE notification_outbox SET payload='[]'::jsonb"))
        assert error.value.orig.__cause__.constraint_name == "ck_notification_outbox_payload_object"
        with pytest.raises(IntegrityError) as error:
            async with tx.begin_nested():
                await tx.execute(
                    text("INSERT INTO max_delivery_budget VALUES (2,clock_timestamp())")
                )
        assert error.value.orig.__cause__.constraint_name == "ck_max_delivery_budget_singleton"
