import pytest
from domain_helpers import change, invariants, invoke, rejects, rows, waiting_offer

from mesto_est.models import AuditLog, Booking, NotificationOutbox, Offer, WaitlistEntry

pytestmark = pytest.mark.integration


async def test_join_duplicate_leave_and_rejoin(world):
    await invoke(world, "book_session")
    joined = await invoke(world, "join_waitlist", user=1)
    assert joined.status == "WAITING" and joined.created
    duplicate = await invoke(world, "join_waitlist", user=1)
    assert duplicate.resource_id == joined.resource_id and not duplicate.created
    left = await invoke(world, "leave_waitlist", user=1, target=joined.resource_id)
    assert left.status == "LEFT"
    new = await invoke(world, "join_waitlist", user=1)
    assert new.resource_id != joined.resource_id
    assert len(await rows(world, WaitlistEntry)) == 2
    await invariants(world)


async def test_cancel_creates_offer_accept_and_sequential_repeat(world):
    _, entry, offer = await waiting_offer(world)
    assert offer.user_id == world.users[1] and offer.waitlist_entry_id == entry.resource_id
    accepted = await invoke(world, "accept_offer", user=1, target=offer.id)
    assert accepted.status == "CONFIRMED"
    events = len(await rows(world, AuditLog))
    messages = len(await rows(world, NotificationOutbox))
    repeated = await invoke(world, "accept_offer", user=1, target=offer.id)
    assert repeated.resource_id == accepted.resource_id
    assert len(await rows(world, Booking)) == 2
    assert len(await rows(world, AuditLog)) == events
    assert len(await rows(world, NotificationOutbox)) == messages
    await invariants(world)


async def test_fifo_uses_sequence_when_joined_times_equal(world):
    booked = await invoke(world, "book_session")
    first = await invoke(world, "join_waitlist", user=1)
    second = await invoke(world, "join_waitlist", user=2)
    await change(world, "UPDATE waitlist_entry SET joined_at='2026-01-01T00:00:00Z'")
    await invoke(world, "cancel_booking", target=booked.resource_id)
    offer = (await rows(world, Offer))[0]
    assert offer.waitlist_entry_id == first.resource_id
    declined = await invoke(world, "decline_offer", user=1, target=offer.id)
    assert declined.status == "DECLINED"
    assert (
        next(e for e in await rows(world, WaitlistEntry) if e.id == first.resource_id).status
        == "LEFT"
    )
    assert (
        next(o for o in await rows(world, Offer) if o.status == "ACTIVE").waitlist_entry_id
        == second.resource_id
    )
    async with rejects("OFFER_NOT_ACTIVE"):
        await invoke(world, "accept_offer", user=1, target=offer.id)
    await invariants(world)


async def test_wrong_user_accept_is_hidden_before_and_after_accept(world):
    _, _, offer = await waiting_offer(world)
    async with rejects("NOT_FOUND"):
        await invoke(world, "accept_offer", user=2, target=offer.id)
    await invoke(world, "accept_offer", user=1, target=offer.id)
    async with rejects("NOT_FOUND"):
        await invoke(world, "accept_offer", user=2, target=offer.id)
    await invariants(world)


async def test_expired_accept_commits_expiration_and_next_offer(world):
    _, _, offer = await waiting_offer(world)
    await invoke(world, "join_waitlist", user=2)
    await change(
        world,
        "UPDATE offer SET created_at=now()-interval '2 hours', "
        "expires_at=now()-interval '1 hour' WHERE id=:id",
        id=offer.id,
    )
    result = await invoke(world, "accept_offer", user=1, target=offer.id)
    assert result.code == "OFFER_EXPIRED"
    offers = await rows(world, Offer)
    assert next(o for o in offers if o.id == offer.id).status == "EXPIRED"
    assert next(o for o in offers if o.status == "ACTIVE").user_id == world.users[2]
    assert not any(b.user_id == world.users[1] for b in await rows(world, Booking))
    await invariants(world)


async def test_capacity_and_incompatible_booking_waitlist(world):
    booked = await invoke(world, "book_session")
    joined = await invoke(world, "join_waitlist")
    assert joined.resource_id == booked.resource_id
    assert not await rows(world, WaitlistEntry)
    full = await invoke(world, "book_session", user=1)
    assert full.code == "NO_CAPACITY"
    await invoke(world, "join_waitlist", user=1)
    async with rejects("WAITLIST_ACTIVE"):
        await invoke(world, "book_session", user=1)
    await invariants(world)


async def test_leave_offered_entry_reallocates_and_repeat_is_noop(world):
    _, entry, offer = await waiting_offer(world)
    await invoke(world, "join_waitlist", user=2)
    await invoke(world, "leave_waitlist", user=1, target=entry.resource_id)
    events = len(await rows(world, AuditLog))
    await invoke(world, "leave_waitlist", user=1, target=entry.resource_id)
    assert len(await rows(world, AuditLog)) == events
    assert next(o for o in await rows(world, Offer) if o.id == offer.id).status == "CANCELLED"
    assert (
        next(o for o in await rows(world, Offer) if o.status == "ACTIVE").user_id == world.users[2]
    )
    await invariants(world)


async def test_join_free_seat_creates_offer_not_confirmed_booking(world):
    result = await invoke(world, "join_waitlist", user=1)
    assert result.status == "OFFERED"
    assert not await rows(world, Booking)
    assert len(await rows(world, Offer)) == 1
    await invariants(world)


@pytest.mark.parametrize(
    "sql,code",
    [
        ("UPDATE event_session SET waitlist_enabled=false", "WAITLIST_DISABLED"),
        ("UPDATE event_session SET status='DRAFT'", "SESSION_CLOSED"),
        ("UPDATE event_session SET starts_at=now()-interval '1 minute'", "SESSION_CLOSED"),
    ],
)
async def test_join_guards_leave_no_rows(world, sql, code):
    await change(world, sql)
    async with rejects(code):
        await invoke(world, "join_waitlist", user=1)
    assert not await rows(world, WaitlistEntry)
    assert not await rows(world, NotificationOutbox)


async def test_repeat_cancel_does_not_allocate_twice(world):
    booked, _, _ = await waiting_offer(world)
    await invoke(world, "join_waitlist", user=2)
    messages = len(await rows(world, NotificationOutbox))
    await invoke(world, "cancel_booking", target=booked.resource_id)
    assert len(await rows(world, Offer)) == 1
    assert len(await rows(world, NotificationOutbox)) == messages
    await invariants(world)


async def test_direct_booking_does_not_overtake_existing_waiter(world):
    booked = await invoke(world, "book_session")
    entry = await invoke(world, "join_waitlist", user=1)
    # Reconstruct an otherwise valid pending allocation after an earlier maintenance gap.
    await change(
        world,
        "UPDATE booking SET status='CANCELLED', cancelled_at=now() WHERE id=:id",
        id=booked.resource_id,
    )
    result = await invoke(world, "book_session", user=2)
    assert result.code == "NO_CAPACITY"
    assert (await rows(world, Offer))[0].waitlist_entry_id == entry.resource_id
    await invariants(world)


async def test_capacity_two_offers_use_two_seats_without_overbooking(world):
    await change(world, "UPDATE event_session SET capacity=2")
    a = await invoke(world, "join_waitlist", user=0)
    b = await invoke(world, "join_waitlist", user=1)
    c = await invoke(world, "join_waitlist", user=2)
    assert (a.status, b.status, c.status) == ("OFFERED", "OFFERED", "WAITING")
    for offer in await rows(world, Offer):
        await invoke(world, "accept_offer", user=world.users.index(offer.user_id), target=offer.id)
    assert len(await rows(world, Booking)) == 2
    await invariants(world)


async def test_accept_rejects_inconsistent_reserved_capacity_without_new_booking(world):
    _, _, offer = await waiting_offer(world)
    from uuid import uuid4

    await change(
        world,
        "INSERT INTO booking(id,session_id,user_id,status) VALUES(:id,:sid,:uid,'CONFIRMED')",
        id=uuid4(),
        sid=world.session_id,
        uid=world.users[2],
    )
    before = len(await rows(world, Booking))
    async with rejects("INVARIANT_VIOLATION"):
        await invoke(world, "accept_offer", user=1, target=offer.id)
    assert len(await rows(world, Booking)) == before
    assert (await rows(world, Offer))[0].status == "ACTIVE"


async def test_expired_offer_then_explicit_rejoin_goes_to_tail(world):
    _, _, offer = await waiting_offer(world)
    older = await invoke(world, "join_waitlist", user=2)
    await change(
        world,
        "UPDATE offer SET created_at=now()-interval '2 hours', "
        "expires_at=now()-interval '1 hour' WHERE id=:id",
        id=offer.id,
    )
    joined = await invoke(world, "join_waitlist", user=1)
    assert joined.status == "WAITING"
    assert (
        next(o for o in await rows(world, Offer) if o.status == "ACTIVE").waitlist_entry_id
        == older.resource_id
    )
    await invariants(world)


async def test_cancel_transaction_rolls_back_domain_audit_outbox_and_receipt_on_failure(world):
    from sqlalchemy import event

    booked = await invoke(world, "book_session")
    await invoke(world, "join_waitlist", user=1)
    audit_count = len(await rows(world, AuditLog))
    outbox_count = len(await rows(world, NotificationOutbox))
    from mesto_est.models import CommandReceipt

    receipt_count = len(await rows(world, CommandReceipt))

    def fail_outbox(conn, cursor, statement, parameters, context, executemany):
        if statement.startswith("INSERT INTO notification_outbox"):
            raise RuntimeError("injected storage failure")

    event.listen(world.db.engine.sync_engine, "before_cursor_execute", fail_outbox)
    try:
        with pytest.raises(RuntimeError, match="injected storage failure"):
            await invoke(world, "cancel_booking", target=booked.resource_id)
    finally:
        event.remove(world.db.engine.sync_engine, "before_cursor_execute", fail_outbox)
    assert (await rows(world, Booking))[0].status == "CONFIRMED"
    assert (await rows(world, WaitlistEntry))[0].status == "WAITING"
    assert not await rows(world, Offer)
    assert len(await rows(world, AuditLog)) == audit_count
    assert len(await rows(world, NotificationOutbox)) == outbox_count
    assert len(await rows(world, CommandReceipt)) == receipt_count
    await invariants(world)
