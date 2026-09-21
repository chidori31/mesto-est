from uuid import uuid4

import pytest
from domain_helpers import invariants, invoke, rejects, rows, waiting_offer

from mesto_est.models import AuditLog, Booking, CommandReceipt, WaitlistEntry

pytestmark = pytest.mark.integration


async def test_old_join_key_returns_terminal_entry_and_conflicting_action_rejected(world):
    await invoke(world, "book_session")
    key = uuid4()
    joined = await invoke(world, "join_waitlist", user=1, key=key)
    await invoke(world, "leave_waitlist", user=1, target=joined.resource_id)
    replay = await invoke(world, "join_waitlist", user=1, key=key)
    assert replay.resource_id == joined.resource_id and replay.status == "LEFT"
    assert len(await rows(world, WaitlistEntry)) == 1
    async with rejects("IDEMPOTENCY_CONFLICT"):
        await invoke(world, "book_session", user=1, key=key)
    await invariants(world)


async def test_accepted_replay_returns_cancelled_booking(world):
    _, _, offer = await waiting_offer(world)
    key = uuid4()
    accepted = await invoke(world, "accept_offer", user=1, target=offer.id, key=key)
    await invoke(world, "cancel_booking", user=1, target=accepted.resource_id)
    replay = await invoke(world, "accept_offer", user=1, target=offer.id, key=key)
    fresh_key = await invoke(world, "accept_offer", user=1, target=offer.id)
    assert replay.resource_id == fresh_key.resource_id == accepted.resource_id
    assert replay.status == fresh_key.status == "CANCELLED"
    assert len(await rows(world, Booking)) == 2
    assert len([r for r in await rows(world, CommandReceipt) if r.command_id == key]) == 1
    await invariants(world)


async def test_duplicate_command_does_not_duplicate_events(world):
    key = uuid4()
    result = await invoke(world, "book_session", key=key)
    events = len(await rows(world, AuditLog))
    replay = await invoke(world, "book_session", key=key)
    assert replay.resource_id == result.resource_id and not replay.created
    assert len(await rows(world, AuditLog)) == events


async def test_old_leave_target_does_not_cancel_new_entry(world):
    await invoke(world, "book_session")
    old = await invoke(world, "join_waitlist", user=1)
    await invoke(world, "leave_waitlist", user=1, target=old.resource_id)
    new = await invoke(world, "join_waitlist", user=1)
    await invoke(world, "leave_waitlist", user=1, target=old.resource_id)
    assert (
        next(e for e in await rows(world, WaitlistEntry) if e.id == new.resource_id).status
        == "WAITING"
    )
    await invariants(world)


async def test_same_command_key_with_different_existing_session_rejected(world):
    from mesto_est.models import EventSession

    key = uuid4()
    original = await invoke(world, "book_session", key=key)
    async with world.db.transaction() as tx:
        source = await tx.get(EventSession, world.session_id)
        other = EventSession(
            organization_id=source.organization_id,
            venue_id=source.venue_id,
            title="Other",
            starts_at=source.starts_at,
            ends_at=source.ends_at,
            capacity=1,
            status="OPEN",
        )
        tx.add(other)
        await tx.flush()
        other_id = other.id
    async with rejects("IDEMPOTENCY_CONFLICT"):
        await invoke(world, "book_session", target=other_id, key=key)
    assert [b.id for b in await rows(world, Booking)] == [original.resource_id]
