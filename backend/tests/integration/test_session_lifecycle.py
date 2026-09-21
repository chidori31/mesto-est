import pytest
from domain_helpers import change, invariants, invoke, rejects, rows, waiting_offer

from mesto_est.models import AuditLog, Booking, EventSession, Offer, WaitlistEntry

pytestmark = pytest.mark.integration


async def test_cancel_session_terminalizes_related_rows_without_allocation(world):
    booked = await invoke(world, "book_session")
    await invoke(world, "join_waitlist", user=1)
    async with rejects("FORBIDDEN"):
        await invoke(world, "cancel_session", user=2)
    cancelled = await invoke(world, "cancel_session", user=3)
    assert cancelled.status == "CANCELLED"
    assert (await rows(world, Booking))[0].status == "CANCELLED"
    assert (await rows(world, WaitlistEntry))[0].status == "LEFT"
    assert not await rows(world, Offer)
    events = len(await rows(world, AuditLog))
    await invoke(world, "cancel_session", user=3)
    assert len(await rows(world, AuditLog)) == events
    async with rejects("SESSION_CLOSED"):
        await invoke(world, "join_waitlist", user=2)
    assert (await invoke(world, "cancel_booking", target=booked.resource_id)).status == "CANCELLED"
    await invariants(world)


async def test_cancel_session_cancels_active_offer_and_rejects_accept(world):
    _, _, offer = await waiting_offer(world)
    await invoke(world, "cancel_session", user=3)
    assert (await rows(world, Offer))[0].status == "CANCELLED"
    async with rejects("SESSION_CLOSED"):
        await invoke(world, "accept_offer", user=1, target=offer.id)
    await invariants(world)


async def test_expiration_domain_operation_is_repeatable(world):
    _, _, offer = await waiting_offer(world)
    await change(
        world,
        "UPDATE offer SET created_at=now()-interval '2 hours', "
        "expires_at=now()-interval '1 hour' WHERE id=:id",
        id=offer.id,
    )
    from mesto_est.participation.service import ParticipationService

    service = ParticipationService(world.db)
    await service.expire_offers(world.session_id)
    events = len(await rows(world, AuditLog))
    await service.expire_offers(world.session_id)
    assert (await rows(world, Offer))[0].status == "EXPIRED"
    assert (await rows(world, WaitlistEntry))[0].status == "LEFT"
    assert len(await rows(world, AuditLog)) == events
    await invariants(world)


async def test_complete_session_preserves_confirmed_bookings(world):
    booked = await invoke(world, "book_session")
    await invoke(world, "join_waitlist", user=1)
    await change(
        world,
        "UPDATE event_session SET starts_at=now()-interval '2 hours', "
        "ends_at=now()-interval '1 hour'",
    )
    from mesto_est.participation.service import ParticipationService

    await ParticipationService(world.db).complete_session(world.session_id)
    assert (await rows(world, EventSession))[0].status == "COMPLETED"
    assert (await rows(world, Booking))[0].status == "CONFIRMED"
    assert (await rows(world, WaitlistEntry))[0].status == "LEFT"
    async with rejects("SESSION_CLOSED"):
        await invoke(world, "cancel_booking", target=booked.resource_id)


async def test_offer_deadline_is_capped_at_session_start(world):
    await change(world, "UPDATE event_session SET starts_at=now()+interval '5 minutes'")
    await invoke(world, "join_waitlist", user=1)
    offer = (await rows(world, Offer))[0]
    session = (await rows(world, EventSession))[0]
    assert offer.expires_at == session.starts_at
    assert offer.created_at < offer.expires_at


async def test_expiration_after_start_does_not_offer_to_next_waiter(world):
    _, _, offer = await waiting_offer(world)
    await invoke(world, "join_waitlist", user=2)
    await change(world, "UPDATE event_session SET starts_at=now()-interval '1 minute'")
    await change(
        world,
        "UPDATE offer SET created_at=now()-interval '2 hours', "
        "expires_at=now()-interval '1 hour' WHERE id=:id",
        id=offer.id,
    )
    from mesto_est.participation.service import ParticipationService

    await ParticipationService(world.db).expire_offers(world.session_id)
    assert len(await rows(world, Offer)) == 1
    assert (await rows(world, Offer))[0].status == "EXPIRED"
    assert (
        next(e for e in await rows(world, WaitlistEntry) if e.user_id == world.users[2]).status
        == "WAITING"
    )
    await invariants(world)


async def test_coordinator_replay_requires_current_active_membership(world):
    from uuid import uuid4

    key = uuid4()
    await invoke(world, "cancel_session", user=3, key=key)
    await change(world, "UPDATE organizer_membership SET active=false")
    async with rejects("FORBIDDEN"):
        await invoke(world, "cancel_session", user=3, key=key)


async def test_session_cancel_notifies_waiting_users_once(world):
    from mesto_est.models import NotificationOutbox

    await invoke(world, "book_session")
    await invoke(world, "join_waitlist", user=1)
    await invoke(world, "cancel_session", user=3)
    waiting_messages = [
        row
        for row in await rows(world, NotificationOutbox)
        if row.recipient_user_id == world.users[1]
    ]
    assert len(waiting_messages) == 1
    assert waiting_messages[0].kind == "waitlist_left"
    assert any(row.event_type == "event_cancelled" for row in await rows(world, AuditLog))
    count = len(await rows(world, NotificationOutbox))
    await invoke(world, "cancel_session", user=3)
    assert len(await rows(world, NotificationOutbox)) == count


async def test_decline_overdue_offer_commits_expired_not_declined(world):
    _, _, offer = await waiting_offer(world)
    await change(
        world,
        "UPDATE offer SET created_at=now()-interval '2 hours', "
        "expires_at=now()-interval '1 hour' WHERE id=:id",
        id=offer.id,
    )
    outcome = await invoke(world, "decline_offer", user=1, target=offer.id)
    assert outcome.code == "OFFER_EXPIRED"
    assert (await rows(world, Offer))[0].status == "EXPIRED"
    assert (await rows(world, WaitlistEntry))[0].status == "LEFT"
    await invariants(world)
