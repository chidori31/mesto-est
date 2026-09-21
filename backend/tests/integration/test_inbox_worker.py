import asyncio
from uuid import uuid4

import pytest
from domain_helpers import change, invariants, rows
from sqlalchemy import text
from test_outbox_worker import Transport, worker

from mesto_est.integrations.max.schemas import BotEvent
from mesto_est.messaging.inbox import InboxStore
from mesto_est.models import Booking, CommandReceipt, NotificationOutbox, WebhookInbox

pytestmark = pytest.mark.integration


async def enqueue(world, *, digest="c" * 64, key=None):
    event = BotEvent(
        kind="message_callback",
        timestamp=1,
        user_id=1,
        callback_id="keyboard",
        can_edit=True,
        payload=f"v1:book:{world.session_id.hex}:{(key or uuid4()).hex}",
    )
    return await InboxStore(world.db).save(digest, event)


async def test_inbox_domain_reply_and_done_commit_atomically_without_network(world):
    await enqueue(world)
    transport = Transport()
    await worker(world, transport).process_one()
    assert not transport.sent
    assert (await rows(world, WebhookInbox))[0].status == "DONE"
    assert len(await rows(world, Booking)) == len(await rows(world, CommandReceipt)) == 1
    reply = next(n for n in await rows(world, NotificationOutbox) if n.kind == "bot_reply")
    await worker(world, transport).deliver_one(record_id=reply.id)
    assert "Вы записаны" in transport.sent[-1][1].text


async def test_failed_final_fence_rolls_back_domain_and_reply(world, monkeypatch):
    from mesto_est.messaging.queue import QueueStore

    await enqueue(world)
    original = QueueStore.finish

    async def stale(self, model, *args, **kwargs):
        if model is WebhookInbox:
            return False
        return await original(self, model, *args, **kwargs)

    monkeypatch.setattr(QueueStore, "finish", stale)
    await worker(world).process_one()
    assert not await rows(world, Booking)
    assert not await rows(world, CommandReceipt)
    assert not await rows(world, NotificationOutbox)
    assert (await rows(world, WebhookInbox))[0].status == "PROCESSING"


async def test_reclaimed_inbox_fences_old_uncommitted_domain_transaction(world, monkeypatch):
    """Replace the real lease while the old processor holds uncommitted business writes."""
    from mesto_est.messaging.queue import QueueStore
    from mesto_est.models import AuditLog, Pass

    record_id = await enqueue(world)
    old_worker = worker(world)
    entered, release = asyncio.Event(), asyncio.Event()
    old_claim = None
    old_pid = None
    finish = old_worker.queue.finish

    async def hold_final_fence(model, claim, status, **kwargs):
        nonlocal old_claim, old_pid
        if model is WebhookInbox:
            old_claim = claim
            tx = kwargs["tx"]
            await tx.flush()  # Booking, pass, receipt, audit and reply really exist uncommitted.
            old_pid = await tx.scalar(text("SELECT pg_backend_pid()"))
            entered.set()
            await release.wait()
        return await finish(model, claim, status, **kwargs)

    monkeypatch.setattr(old_worker.queue, "finish", hold_final_fence)
    processing = asyncio.create_task(old_worker.process_one(record_id=record_id))
    try:
        async with asyncio.timeout(2):
            await entered.wait()
        async with world.db.transaction() as tx:
            replacement_pid = await tx.scalar(text("SELECT pg_backend_pid()"))
            assert replacement_pid != old_pid
            await tx.execute(
                text(
                    "UPDATE webhook_inbox SET lease_until=clock_timestamp()-interval '1 second' "
                    "WHERE id=:id"
                ),
                {"id": record_id},
            )
        fresh = await QueueStore(world.db).claim(WebhookInbox, record_id=record_id)
        assert fresh.token != old_claim.token and fresh.attempts == 2
        assert not processing.done()
        release.set()
        assert await asyncio.wait_for(processing, 3)
        for model in (Booking, Pass, CommandReceipt, AuditLog, NotificationOutbox):
            assert not await rows(world, model)
        persisted = (await rows(world, WebhookInbox))[0]
        assert persisted.status == "PROCESSING" and persisted.claim_token == fresh.token
        # The new owner can now commit the same business command exactly once.
        await worker(world).processor.process(fresh)
        assert (await rows(world, WebhookInbox))[0].status == "DONE"
        assert len(await rows(world, Booking)) == len(await rows(world, Pass)) == 1
        assert len(await rows(world, CommandReceipt)) == 1
        notifications = await rows(world, NotificationOutbox)
        assert len([row for row in notifications if row.kind == "booking_confirmed"]) == 1
        assert len([row for row in notifications if row.kind == "bot_reply"]) == 1
        await invariants(world)
    finally:
        release.set()
        if not processing.done():
            processing.cancel()
        await asyncio.gather(processing, return_exceptions=True)


async def test_concurrent_duplicate_inbox_commands_have_one_business_effect(world):
    key = uuid4()
    await enqueue(world, key=key)
    await enqueue(world, key=key, digest="d" * 64)
    await asyncio.gather(worker(world).process_one(), worker(world).process_one())
    assert all(r.status == "DONE" for r in await rows(world, WebhookInbox))
    assert len(await rows(world, Booking)) == len(await rows(world, CommandReceipt)) == 1
    assert (
        len([n for n in await rows(world, NotificationOutbox) if n.kind == "booking_confirmed"])
        == 1
    )
    await invariants(world)


async def test_reply_delivery_refreshes_cancelled_booking(world):
    from domain_helpers import invoke

    await enqueue(world)
    await worker(world).process_one()
    booking = (await rows(world, Booking))[0]
    await invoke(world, "cancel_booking", target=booking.id)
    reply = next(n for n in await rows(world, NotificationOutbox) if n.kind == "bot_reply")
    transport = Transport()
    await worker(world, transport).deliver_one(record_id=reply.id)
    assert "отменена" in transport.sent[-1][1].text
    assert not any(
        b.text == "Не смогу прийти" for row in transport.sent[-1][1].buttons for b in row
    )


async def test_shared_postgres_rate_gate_across_instances(world):
    from mesto_est.messaging.rate_limit import DatabaseRateLimiter

    first, second = DatabaseRateLimiter(world.db), DatabaseRateLimiter(world.db)
    assert await first.try_acquire()
    assert not await second.try_acquire()
    await change(
        world, "UPDATE max_delivery_budget SET next_send_at=clock_timestamp()-interval '1 second'"
    )
    results = await asyncio.gather(first.try_acquire(), second.try_acquire())
    assert results.count(True) == 1
