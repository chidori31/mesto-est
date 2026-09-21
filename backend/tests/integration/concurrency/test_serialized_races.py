"""Persisted invariants after deliberately overlapping PostgreSQL transactions."""

import asyncio
from uuid import uuid4

import pytest
from domain_helpers import change, invariants, invoke, rows, waiting_offer
from race_helpers import GateService, blocked_by, command, error, execute, expire, one_effect, race
from sqlalchemy import select, text

from mesto_est.models import AuditLog, Booking, EventSession, Offer, WaitlistEntry

pytestmark = pytest.mark.integration


async def set_capacity(world, value):
    await change(
        world,
        "UPDATE event_session SET capacity=:value, status='OPEN' WHERE id=:id",
        value=value,
        id=world.session_id,
    )


@pytest.mark.parametrize("same_key", [True, False], ids=["same-key", "different-keys"])
async def test_simultaneous_same_offer_accept_creates_one_booking(world, same_key):
    _, _, offer = await waiting_offer(world)
    key = uuid4()
    results = await race(
        world,
        execute(command(world, "accept_offer", 1, offer.id, key)),
        execute(command(world, "accept_offer", 1, offer.id, key if same_key else uuid4())),
    )
    assert results[0].resource_id == results[1].resource_id
    bookings = [b for b in await rows(world, Booking) if b.source_offer_id == offer.id]
    assert len(bookings) == 1 and bookings[0].status == "CONFIRMED"
    await one_effect(world, "offer_accepted", offer.id)
    await one_effect(world, "booking_confirmed", bookings[0].id, notification=True)
    await invariants(world)


async def test_simultaneous_distinct_offers_accept_capacity_two(world):
    await set_capacity(world, 2)
    await invoke(world, "join_waitlist", user=0)
    await invoke(world, "join_waitlist", user=1)
    offers = await rows(world, Offer)
    assert len(offers) == 2
    results = await race(
        world,
        execute(command(world, "accept_offer", 0, offers[0].id)),
        execute(command(world, "accept_offer", 1, offers[1].id)),
    )
    assert all(result.status == "CONFIRMED" for result in results)
    assert len({result.resource_id for result in results}) == 2
    assert len([b for b in await rows(world, Booking) if b.status == "CONFIRMED"]) == 2
    await invariants(world)


async def test_two_users_compete_for_one_unreserved_place(world):
    results = await race(
        world,
        execute(command(world, "book_session", 0)),
        execute(command(world, "book_session", 1)),
    )
    assert results[0].status == "CONFIRMED"
    assert results[1].code == "NO_CAPACITY"
    assert len(await rows(world, Booking)) == 1
    await invariants(world)


@pytest.mark.parametrize("cancel_first", [True, False], ids=["cancel-first", "accept-first"])
async def test_cancel_booking_vs_accept_offer(world, cancel_first):
    await set_capacity(world, 2)
    booked = await invoke(world, "book_session", user=0)
    await invoke(world, "join_waitlist", user=1)
    await invoke(world, "join_waitlist", user=2)
    offer = (await rows(world, Offer))[0]
    operations = [
        execute(command(world, "cancel_booking", 0, booked.resource_id)),
        execute(command(world, "accept_offer", 1, offer.id)),
    ]
    results = await race(world, *(operations if cancel_first else operations[::-1]))
    assert {result.status for result in results} == {"CONFIRMED", "CANCELLED"}
    bookings = await rows(world, Booking)
    assert len([b for b in bookings if b.status == "CONFIRMED"]) == 1
    active = [o for o in await rows(world, Offer) if o.status == "ACTIVE"]
    assert len(active) == 1 and active[0].user_id == world.users[2]
    await one_effect(world, "booking_cancelled", booked.resource_id, notification=True)
    await invariants(world)


@pytest.mark.parametrize("accept_first", [True, False], ids=["accept-first", "expire-first"])
@pytest.mark.parametrize("due", [True, False], ids=["already-due", "not-due"])
async def test_expiration_vs_accept(world, accept_first, due):
    _, _, offer = await waiting_offer(world)
    if due:
        await change(
            world,
            "UPDATE offer SET created_at=clock_timestamp()-interval '2 seconds', "
            "expires_at=clock_timestamp()-interval '1 second' WHERE id=:id",
            id=offer.id,
        )
    operations = [execute(command(world, "accept_offer", 1, offer.id)), expire(world)]
    results = await race(world, *(operations if accept_first else operations[::-1]))
    accepted = results[0 if accept_first else 1]
    persisted = (await rows(world, Offer))[0]
    if due:
        if accept_first:
            assert accepted.code == "OFFER_EXPIRED"
        else:
            error(accepted, "OFFER_EXPIRED")
        assert persisted.status == "EXPIRED"
        assert not [b for b in await rows(world, Booking) if b.source_offer_id == offer.id]
        await one_effect(world, "offer_expired", offer.id, notification=True)
    else:
        assert accepted.status == "CONFIRMED"
        assert persisted.status == "ACCEPTED"
        await one_effect(world, "offer_accepted", offer.id)
    await invariants(world)


async def test_accept_uses_database_clock_after_waiting_for_session_lock(world):
    _, _, offer = await waiting_offer(world)
    follower = GateService(world.db)
    task = None
    try:
        async with world.db.transaction() as setup:
            deadline = await setup.scalar(
                text(
                    "UPDATE offer SET expires_at=clock_timestamp()+interval '700 milliseconds' "
                    "WHERE id=:id RETURNING expires_at"
                ),
                {"id": offer.id},
            )
        async with world.db.transaction() as holder:
            await holder.scalar(
                select(EventSession).where(EventSession.id == world.session_id).with_for_update()
            )
            holder_pid = await holder.scalar(text("SELECT pg_backend_pid()"))
            # The offer is valid when accept begins; its deadline passes while it waits.
            task = asyncio.create_task(
                follower.execute(command(world, "accept_offer", 1, offer.id))
            )
            async with asyncio.timeout(2):
                await follower.attempted.wait()
            await blocked_by(world.db, follower.pid, holder_pid)
            assert await holder.scalar(
                text("SELECT clock_timestamp() < :deadline"), {"deadline": deadline}
            )
            async with asyncio.timeout(1.5):
                while not await holder.scalar(
                    text("SELECT clock_timestamp() >= :deadline"), {"deadline": deadline}
                ):
                    pass
            assert not follower.acquired.is_set()
        result = await asyncio.wait_for(task, 3)
        assert result.code == "OFFER_EXPIRED"
        assert (await rows(world, Offer))[0].status == "EXPIRED"
        assert not [b for b in await rows(world, Booking) if b.source_offer_id == offer.id]
        await invariants(world)
    finally:
        if task is not None and not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)


@pytest.mark.parametrize("same_key", [True, False], ids=["same-key", "different-keys"])
async def test_two_cancellations_of_same_booking_allocate_once(world, same_key):
    booked = await invoke(world, "book_session")
    await invoke(world, "join_waitlist", user=1)
    await invoke(world, "join_waitlist", user=2)
    key = uuid4()
    results = await race(
        world,
        execute(command(world, "cancel_booking", 0, booked.resource_id, key)),
        execute(command(world, "cancel_booking", 0, booked.resource_id, key if same_key else None)),
    )
    assert all(result.status == "CANCELLED" for result in results)
    offers = await rows(world, Offer)
    assert len(offers) == 1 and offers[0].user_id == world.users[1]
    await one_effect(world, "booking_cancelled", booked.resource_id, notification=True)
    await one_effect(world, "offer_created", offers[0].id, notification=True)
    await invariants(world)


async def test_two_distinct_booking_cancellations_fill_two_places(world):
    await set_capacity(world, 2)
    first = await invoke(world, "book_session", user=0)
    second = await invoke(world, "book_session", user=1)
    await invoke(world, "join_waitlist", user=2)
    await invoke(world, "join_waitlist", user=3)
    results = await race(
        world,
        execute(command(world, "cancel_booking", 0, first.resource_id)),
        execute(command(world, "cancel_booking", 1, second.resource_id)),
    )
    assert all(result.status == "CANCELLED" for result in results)
    offers = await rows(world, Offer)
    assert len(offers) == 2
    assert {o.user_id for o in offers} == {world.users[2], world.users[3]}
    assert all(o.status == "ACTIVE" for o in offers)
    await invariants(world)


async def test_concurrent_offer_creation_allocates_single_reservation(world):
    await invoke(world, "book_session")
    await invoke(world, "join_waitlist", user=1)
    await invoke(world, "join_waitlist", user=2)
    await set_capacity(world, 2)
    await race(world, expire(world), expire(world))
    offers = await rows(world, Offer)
    assert len(offers) == 1 and offers[0].user_id == world.users[1]
    await one_effect(world, "offer_created", offers[0].id, notification=True)
    await invariants(world)


@pytest.mark.parametrize("same_key", [True, False], ids=["same-key", "different-keys"])
async def test_concurrent_duplicate_join_has_one_active_entry(world, same_key):
    await invoke(world, "book_session")
    key = uuid4()
    results = await race(
        world,
        execute(command(world, "join_waitlist", 1, key=key)),
        execute(command(world, "join_waitlist", 1, key=key if same_key else None)),
    )
    assert results[0].resource_id == results[1].resource_id
    entries = await rows(world, WaitlistEntry)
    assert len(entries) == 1 and entries[0].status == "WAITING"
    await one_effect(world, "waitlist_joined", entries[0].id)
    await invariants(world)


async def test_concurrent_join_preserves_commit_lock_order_fifo(world):
    booked = await invoke(world, "book_session")
    await race(
        world,
        execute(command(world, "join_waitlist", 2)),
        execute(command(world, "join_waitlist", 1)),
    )
    await invoke(world, "cancel_booking", target=booked.resource_id)
    offer = (await rows(world, Offer))[0]
    assert offer.user_id == world.users[2]
    entries = sorted(await rows(world, WaitlistEntry), key=lambda e: (e.joined_at, e.queue_seq))
    assert [entry.user_id for entry in entries] == [world.users[2], world.users[1]]
    await invariants(world)


async def test_concurrent_joins_to_free_place_create_one_offer(world):
    await race(
        world,
        execute(command(world, "join_waitlist", 0)),
        execute(command(world, "join_waitlist", 1)),
    )
    offers = await rows(world, Offer)
    assert len(offers) == 1 and offers[0].user_id == world.users[0]
    entries = await rows(world, WaitlistEntry)
    assert {entry.status for entry in entries} == {"OFFERED", "WAITING"}
    await invariants(world)


@pytest.mark.parametrize("leave_first", [True, False], ids=["leave-first", "cancel-first"])
async def test_waiting_entry_leave_vs_booking_cancellation(world, leave_first):
    booking = await invoke(world, "book_session")
    first = await invoke(world, "join_waitlist", user=1)
    await invoke(world, "join_waitlist", user=2)
    operations = [
        execute(command(world, "leave_waitlist", 1, first.resource_id)),
        execute(command(world, "cancel_booking", 0, booking.resource_id)),
    ]
    await race(world, *(operations if leave_first else operations[::-1]))
    offers = await rows(world, Offer)
    active = [offer for offer in offers if offer.status == "ACTIVE"]
    assert len(active) == 1 and active[0].user_id == world.users[2]
    entry = next(
        entry for entry in await rows(world, WaitlistEntry) if entry.id == first.resource_id
    )
    assert entry.status == "LEFT"
    assert len(offers) == (1 if leave_first else 2)
    await invariants(world)


async def test_fifo_tie_breaker_survives_concurrent_allocators(world):
    await invoke(world, "book_session")
    first = await invoke(world, "join_waitlist", user=2)
    second = await invoke(world, "join_waitlist", user=1)
    await change(
        world,
        "UPDATE waitlist_entry SET joined_at='2030-01-01T00:00:00Z' WHERE session_id=:id",
        id=world.session_id,
    )
    await set_capacity(world, 2)
    await race(world, expire(world), expire(world))
    offer = (await rows(world, Offer))[0]
    assert offer.waitlist_entry_id == first.resource_id
    entries = {entry.id: entry for entry in await rows(world, WaitlistEntry)}
    assert entries[first.resource_id].joined_at == entries[second.resource_id].joined_at
    assert entries[first.resource_id].queue_seq < entries[second.resource_id].queue_seq
    await invariants(world)


@pytest.mark.parametrize("leave_first", [True, False], ids=["leave-first", "accept-first"])
async def test_leave_offered_entry_vs_accept(world, leave_first):
    _, joined, offer = await waiting_offer(world)
    operations = [
        execute(command(world, "leave_waitlist", 1, joined.resource_id)),
        execute(command(world, "accept_offer", 1, offer.id)),
    ]
    results = await race(world, *(operations if leave_first else operations[::-1]))
    if leave_first:
        assert results[0].status == "LEFT"
        error(results[1], "OFFER_NOT_ACTIVE")
        assert not [b for b in await rows(world, Booking) if b.source_offer_id == offer.id]
    else:
        assert results[0].status == "CONFIRMED"
        assert results[1].status == "FULFILLED"
    await invariants(world)


@pytest.mark.parametrize("cancel_first", [True, False], ids=["cancel-first", "accept-first"])
async def test_cancel_session_vs_accept(world, cancel_first):
    _, _, offer = await waiting_offer(world)
    operations = [
        execute(command(world, "cancel_session", 3)),
        execute(command(world, "accept_offer", 1, offer.id)),
    ]
    results = await race(world, *(operations if cancel_first else operations[::-1]))
    if cancel_first:
        error(results[1], "SESSION_CLOSED")
        assert not [b for b in await rows(world, Booking) if b.source_offer_id == offer.id]
    else:
        assert results[0].status == "CONFIRMED"
        booking = next(b for b in await rows(world, Booking) if b.source_offer_id == offer.id)
        assert booking.status == "CANCELLED"
    assert (await rows(world, EventSession))[0].status == "CANCELLED"
    await invariants(world)


@pytest.mark.parametrize("book_first", [True, False], ids=["book-first", "allocator-first"])
async def test_direct_booking_vs_allocator_preserves_waitlist_priority(world, book_first):
    await invoke(world, "book_session", user=0)
    await invoke(world, "join_waitlist", user=1)
    await set_capacity(world, 2)
    operations = [execute(command(world, "book_session", 2)), expire(world)]
    results = await race(world, *(operations if book_first else operations[::-1]))
    assert results[0 if book_first else 1].code == "NO_CAPACITY"
    offers = await rows(world, Offer)
    assert len(offers) == 1 and offers[0].user_id == world.users[1]
    assert not [b for b in await rows(world, Booking) if b.user_id == world.users[2]]
    await invariants(world)


@pytest.mark.parametrize("wrong_first", [True, False], ids=["wrong-first", "owner-first"])
async def test_wrong_user_cannot_accept_racing_with_owner(world, wrong_first):
    _, _, offer = await waiting_offer(world)
    operations = [
        execute(command(world, "accept_offer", 2, offer.id)),
        execute(command(world, "accept_offer", 1, offer.id)),
    ]
    results = await race(world, *(operations if wrong_first else operations[::-1]))
    error(results[0 if wrong_first else 1], "NOT_FOUND")
    assert results[1 if wrong_first else 0].status == "CONFIRMED"
    booking = next(b for b in await rows(world, Booking) if b.source_offer_id == offer.id)
    assert booking.user_id == world.users[1]
    await invariants(world)


@pytest.mark.parametrize("decline_first", [True, False], ids=["decline-first", "accept-first"])
async def test_decline_vs_accept_has_one_terminal_outcome(world, decline_first):
    _, _, offer = await waiting_offer(world)
    operations = [
        execute(command(world, "decline_offer", 1, offer.id)),
        execute(command(world, "accept_offer", 1, offer.id)),
    ]
    results = await race(world, *(operations if decline_first else operations[::-1]))
    error(results[1], "OFFER_NOT_ACTIVE")
    persisted = (await rows(world, Offer))[0]
    assert persisted.status == ("DECLINED" if decline_first else "ACCEPTED")
    assert results[0].status == ("DECLINED" if decline_first else "CONFIRMED")
    await invariants(world)


@pytest.mark.parametrize("cancel_first", [True, False], ids=["cancel-first", "replay-first"])
@pytest.mark.parametrize("same_key", [True, False], ids=["receipt-replay", "semantic-replay"])
async def test_cancel_accepted_booking_vs_accept_replay_never_resurrects(
    world, cancel_first, same_key
):
    _, _, offer = await waiting_offer(world)
    key = uuid4()
    booking = await invoke(world, "accept_offer", user=1, target=offer.id, key=key)
    operations = [
        execute(command(world, "cancel_booking", 1, booking.resource_id)),
        execute(command(world, "accept_offer", 1, offer.id, key if same_key else None)),
    ]
    results = await race(world, *(operations if cancel_first else operations[::-1]))
    assert {result.resource_id for result in results} == {booking.resource_id}
    replay = results[1 if cancel_first else 0]
    assert replay.status == ("CANCELLED" if cancel_first else "CONFIRMED")
    persisted = [b for b in await rows(world, Booking) if b.source_offer_id == offer.id]
    assert len(persisted) == 1 and persisted[0].status == "CANCELLED"
    assert (await rows(world, Offer))[0].status == "ACCEPTED"
    await one_effect(world, "booking_confirmed", booking.resource_id, notification=True)
    await one_effect(world, "booking_cancelled", booking.resource_id, notification=True)
    await invariants(world)


@pytest.mark.parametrize("book_first", [True, False], ids=["book-first", "join-first"])
async def test_same_user_book_vs_join_keeps_participation_compatible(world, book_first):
    operations = [
        execute(command(world, "book_session", 0)),
        execute(command(world, "join_waitlist", 0)),
    ]
    results = await race(world, *(operations if book_first else operations[::-1]))
    if book_first:
        assert results[0].resource_id == results[1].resource_id
        assert len(await rows(world, Booking)) == 1
        assert not await rows(world, WaitlistEntry)
    else:
        error(results[1], "WAITLIST_ACTIVE")
        assert not await rows(world, Booking)
        assert len(await rows(world, WaitlistEntry)) == 1
        assert len(await rows(world, Offer)) == 1
    await invariants(world)


async def test_corrupt_overreserved_fixture_fails_closed_for_two_accepts(world):
    """Inject invalid capacity via SQL; this is not a supported capacity-edit use case."""
    await set_capacity(world, 2)
    await invoke(world, "join_waitlist", user=0)
    await invoke(world, "join_waitlist", user=1)
    offers = await rows(world, Offer)
    assert len(offers) == 2
    await change(
        world,
        "UPDATE event_session SET capacity=1 WHERE id=:id",
        id=world.session_id,
    )
    results = await race(
        world,
        execute(command(world, "accept_offer", 0, offers[0].id)),
        execute(command(world, "accept_offer", 1, offers[1].id)),
    )
    for result in results:
        error(result, "INVARIANT_VIOLATION")
    assert not await rows(world, Booking)
    assert all(offer.status == "ACTIVE" for offer in await rows(world, Offer))
    assert all(entry.status == "OFFERED" for entry in await rows(world, WaitlistEntry))
    assert not [
        audit
        for audit in await rows(world, AuditLog)
        if audit.event_type in {"booking_confirmed", "offer_accepted"}
    ]
    # The corrupt initial state is unchanged, not repaired by accepting either offer.
