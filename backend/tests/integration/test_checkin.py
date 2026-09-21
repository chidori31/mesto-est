import re

import pytest
from domain_helpers import change, invoke, rejects, rows, waiting_offer

from mesto_est.auth.actor import Actor
from mesto_est.models import AuditLog, Booking, CheckIn, Pass


async def credential(world):
    booked = await invoke(world, "book_session")
    passes = await rows(world, Pass)
    assert len(passes) == 1, "Booking transaction must issue a pass"
    return booked, passes[0]


async def admit(world, token=None, short_code=None, user=3, session=None):
    from mesto_est.checkin.service import CheckInService

    return await CheckInService(world.db).check_in(
        Actor(world.users[user]),
        session or world.session_id,
        token=token,
        short_code=short_code,
    )


async def test_booking_and_offer_accept_issue_stable_random_pass(world):
    booking, entry, offer = await waiting_offer(world)
    accepted = await invoke(world, "accept_offer", user=1, target=offer.id)
    await invoke(world, "accept_offer", user=1, target=offer.id)
    passes = await rows(world, Pass)
    assert {p.booking_id for p in passes} == {booking.resource_id, accepted.resource_id}
    assert len({p.token for p in passes}) == 2
    for p in passes:
        assert re.fullmatch("[0-9a-f]{32}", p.token)
        assert re.fullmatch("[0-9A-HJKMNP-TV-Z]{10}", p.short_code)
        assert p.token != p.booking_id.hex
    assert next(p for p in passes if p.booking_id == booking.resource_id).revoked_at


async def test_valid_pass_and_duplicate_return_same_checkin(world):
    _, p = await credential(world)
    first = await admit(world, token=p.token)
    repeat = await admit(world, token=p.token)
    assert first["status"] == "CHECKED_IN"
    assert repeat["status"] == "ALREADY_CHECKED_IN"
    assert repeat["message"] == "Пропуск уже использован"
    assert first["check_in"] == repeat["check_in"]
    assert len(await rows(world, CheckIn)) == 1
    assert len([a for a in await rows(world, AuditLog) if a.event_type == "checked_in"]) == 1
    assert (await rows(world, Booking))[0].status == "CONFIRMED"


async def test_short_code_fallback_and_invalid_code(world):
    _, p = await credential(world)
    async with rejects("PASS_NOT_FOUND"):
        await admit(world, token="0" * 32)
    result = await admit(
        world, short_code=p.short_code[:5].lower() + "-" + p.short_code[5:].lower()
    )
    assert result["status"] == "CHECKED_IN"
    assert (await admit(world, token=p.token))["status"] == "ALREADY_CHECKED_IN"


@pytest.mark.parametrize("kind", ["booking", "session", "ended", "revoked", "draft"])
async def test_invalidated_pass_cannot_check_in(world, kind):
    booked, p = await credential(world)
    if kind == "booking":
        await invoke(world, "cancel_booking", target=booked.resource_id)
    if kind == "session":
        await invoke(world, "cancel_session", user=3)
    if kind == "ended":
        await change(
            world,
            "UPDATE event_session SET starts_at=now()-interval '2 hours', "
            "ends_at=now()-interval '1 hour'",
        )
    if kind == "draft":
        await change(world, "UPDATE event_session SET status='DRAFT'")
    if kind == "revoked":
        await change(world, "UPDATE pass SET revoked_at=now()")
    async with rejects("PASS_INVALID"):
        await admit(world, token=p.token)
    assert not await rows(world, CheckIn)


async def test_permission_checked_even_for_repeat_and_history_retained(world):
    booked, p = await credential(world)
    async with rejects("FORBIDDEN"):
        await admit(world, token=p.token, user=1)
    await admit(world, token=p.token)
    async with rejects("ALREADY_CHECKED_IN"):
        await invoke(world, "cancel_booking", target=booked.resource_id)
    await invoke(world, "cancel_session", user=3)
    repeat = await admit(world, token=p.token)
    assert repeat["status"] == "ALREADY_CHECKED_IN"
    assert repeat["booking_status"] == "CANCELLED"
    await change(world, "UPDATE organizer_membership SET active=false")
    async with rejects("FORBIDDEN"):
        await admit(world, token=p.token)


async def test_owner_issue_repairs_legacy_once_without_reviving_cancelled(world):
    from mesto_est.checkin.service import CheckInService

    async with world.db.transaction() as tx:
        booking = Booking(session_id=world.session_id, user_id=world.users[0])
        tx.add(booking)
        await tx.flush()
    service = CheckInService(world.db)
    async with rejects("NOT_FOUND"):
        await service.issue_for_owner(Actor(world.users[1]), booking.id)
    await service.issue_for_owner(Actor(world.users[0]), booking.id)
    await service.issue_for_owner(Actor(world.users[0]), booking.id)
    assert len(await rows(world, Pass)) == 1


async def test_issuance_failure_rolls_back_booking(world, monkeypatch):
    import mesto_est.checkin.issuance as issuance

    def fail():
        raise RuntimeError("test CSPRNG outage")

    monkeypatch.setattr(issuance, "new_token", fail)
    with pytest.raises(RuntimeError):
        await invoke(world, "book_session")
    assert not await rows(world, Booking)
    assert not await rows(world, Pass)
    assert not await rows(world, AuditLog)


@pytest.mark.parametrize("field", ["token", "short_code"])
@pytest.mark.parametrize("exhausted", [False, True])
async def test_unique_credential_collision_is_bounded_and_atomic(
    world, monkeypatch, field, exhausted
):
    import mesto_est.checkin.issuance as issuance
    from mesto_est.models import NotificationOutbox

    await change(world, "UPDATE event_session SET capacity=2")
    _, existing = await credential(world)
    old_audits = len(await rows(world, AuditLog))
    old_outbox = len(await rows(world, NotificationOutbox))
    duplicate = getattr(existing, field)
    replacement = "f" * 32 if field == "token" else "Z" * 10
    values = iter([duplicate] * 3 if exhausted else [duplicate, replacement])
    monkeypatch.setattr(issuance, "new_" + field, lambda: next(values))
    if exhausted:
        async with rejects("PASS_ISSUANCE_FAILED"):
            await invoke(world, "book_session", user=1)
        assert len(await rows(world, Booking)) == 1 and len(await rows(world, Pass)) == 1
        assert len(await rows(world, AuditLog)) == old_audits
        assert len(await rows(world, NotificationOutbox)) == old_outbox
    else:
        result = await invoke(world, "book_session", user=1)
        passes = await rows(world, Pass)
        assert len(passes) == 2
        assert (
            getattr(next(p for p in passes if p.booking_id == result.resource_id), field)
            == replacement
        )


async def test_wrong_session_and_cross_organization_credentials_are_rejected(world):
    from mesto_est.models import EventSession, Organization, OrganizerMembership, Venue

    _, p = await credential(world)
    async with world.db.transaction() as tx:
        current = await tx.get(EventSession, world.session_id)
        another = EventSession(
            organization_id=world.org_id,
            venue_id=current.venue_id,
            title="Other",
            capacity=1,
            starts_at=current.starts_at,
            ends_at=current.ends_at,
            status="OPEN",
        )
        org = Organization(name="Foreign")
        tx.add(org)
        await tx.flush()
        venue = Venue(organization_id=org.id, name="Other", address="Private")
        tx.add(venue)
        await tx.flush()
        foreign = EventSession(
            organization_id=org.id,
            venue_id=venue.id,
            title="Foreign",
            capacity=1,
            starts_at=current.starts_at,
            ends_at=current.ends_at,
            status="OPEN",
        )
        tx.add_all(
            [another, foreign, OrganizerMembership(organization_id=org.id, user_id=world.users[1])]
        )
        await tx.flush()
    async with rejects("PASS_WRONG_SESSION"):
        await admit(world, token=p.token, session=another.id)
    async with rejects("FORBIDDEN"):
        await admit(world, token=p.token, session=foreign.id)
    async with rejects("PASS_NOT_FOUND"):
        await admit(world, token=p.token, session=foreign.id, user=1)
    assert not await rows(world, CheckIn)


async def test_audit_failure_rolls_back_checkin(world):
    from sqlalchemy import event
    from sqlalchemy.orm import Session

    _, p = await credential(world)

    def fail(session, *args):
        if any(isinstance(x, AuditLog) and x.event_type == "checked_in" for x in session.new):
            raise RuntimeError("test audit outage")

    event.listen(Session, "before_flush", fail)
    try:
        with pytest.raises(RuntimeError):
            await admit(world, token=p.token)
    finally:
        event.remove(Session, "before_flush", fail)
    assert not await rows(world, CheckIn)
    assert not [x for x in await rows(world, AuditLog) if x.event_type == "checked_in"]
