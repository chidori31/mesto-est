from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select

from mesto_est.auth.actor import Actor
from mesto_est.models import (
    Booking,
    EventSession,
    NotificationOutbox,
    Organization,
    Pass,
    WaitlistEntry,
)
from mesto_est.participation.contracts import Action, Command
from mesto_est.participation.service import ParticipationService
from mesto_est.settings import Settings


def demo_settings(settings):
    return Settings(
        database_url=settings.database_url, app_env="development", demo_mode=True, _env_file=None
    )


async def test_seed_repeat_preserves_progress_and_reset_preserves_real_data(world, settings):
    from mesto_est.demo import DEMO_ORGANIZATION, Demo

    demo = Demo(world.db, demo_settings(settings))
    first = await demo.seed()
    session_id = UUID(first["session_id"])
    async with world.db.session() as tx:
        event = await tx.get(EventSession, session_id)
        assert event.capacity == 1 and event.is_demo and event.status == "FULL"
        a = await tx.scalar(select(Booking).where(Booking.session_id == session_id))
        b = await tx.scalar(select(WaitlistEntry).where(WaitlistEntry.session_id == session_id))
        old_pass = await tx.scalar(select(Pass).where(Pass.booking_id == a.id))
        assert a.status == "CONFIRMED" and b.status == "WAITING"
        real_before = (await tx.get(EventSession, world.session_id)).status
    await ParticipationService(world.db).execute(
        Command(Action.CANCEL_BOOKING, Actor(a.user_id), a.id, uuid4())
    )
    assert await demo.seed() == first
    run = uuid4()
    reset = await demo.reset(DEMO_ORGANIZATION, run)
    assert reset != first
    assert await demo.reset(DEMO_ORGANIZATION, run) == reset
    assert await demo.seed() == reset
    async with world.db.session() as tx:
        assert (await tx.get(EventSession, session_id)).status == "CANCELLED"
        assert (await tx.get(Pass, old_pass.id)).revoked_at is not None
        assert (await tx.get(EventSession, world.session_id)).status == real_before
        assert await tx.scalar(select(func.count()).select_from(EventSession)) == 3
        active = (
            await tx.scalars(
                select(NotificationOutbox).where(
                    NotificationOutbox.aggregate_id.in_([session_id, a.id, b.id]),
                    NotificationOutbox.status.in_(["PENDING", "PROCESSING"]),
                )
            )
        ).all()
        assert active == []


async def test_demo_reset_refuses_real_organization_and_mixed_session(world, settings):
    from mesto_est.demo import DEMO_ORGANIZATION, Demo

    demo = Demo(world.db, demo_settings(settings))
    with pytest.raises(ValueError):
        await demo.reset(world.org_id, uuid4())
    first = await demo.seed()
    async with world.db.transaction() as tx:
        event = await tx.get(EventSession, UUID(first["session_id"]))
        event.is_demo = False
    with pytest.raises(ValueError):
        await demo.reset(DEMO_ORGANIZATION, uuid4())
    async with world.db.session() as tx:
        assert (await tx.get(Organization, DEMO_ORGANIZATION)).demo_run_id == UUID(first["run_id"])
        assert (await tx.get(EventSession, event.id)).status == "FULL"


async def test_demo_disabled_and_full_scenario(world, settings):
    from mesto_est.demo import Demo

    with pytest.raises(ValueError):
        await Demo(world.db, settings).seed()
    demo = Demo(world.db, demo_settings(settings))
    await demo.seed()
    result = await demo.scenario()
    assert result["confirmed"] == 1
    assert result["checked_in"] == 1
    assert result["duplicate_checkin_reused"] is True
    assert result["active_offers"] == 0


async def test_concurrent_seed_and_reset_are_idempotent(world, settings):
    import asyncio

    from mesto_est.demo import DEMO_ORGANIZATION, Demo

    demo = Demo(world.db, demo_settings(settings))
    first, second = await asyncio.gather(demo.seed(), demo.seed())
    assert first == second
    run = uuid4()
    first, second = await asyncio.gather(
        demo.reset(DEMO_ORGANIZATION, run), demo.reset(DEMO_ORGANIZATION, run)
    )
    assert first == second
    async with world.db.session() as tx:
        assert await tx.scalar(select(func.count()).select_from(EventSession)) == 3


async def test_reset_rollback_and_stale_pass(world, settings, monkeypatch):
    from mesto_est.checkin.service import CheckInService
    from mesto_est.demo import DEMO_ORGANIZATION, USERS, Demo
    from mesto_est.participation.contracts import DomainError

    demo = Demo(world.db, demo_settings(settings))
    first = await demo.seed()
    await demo.scenario()
    async with world.db.session() as tx:
        credential = await tx.scalar(
            select(Pass)
            .join(Booking)
            .where(Booking.session_id == UUID(first["session_id"]), Booking.user_id == USERS[0])
        )
    original = demo.new_run

    async def fail(*args):
        raise RuntimeError("simulate failure before commit")

    monkeypatch.setattr(demo, "new_run", fail)
    with pytest.raises(RuntimeError):
        await demo.reset(DEMO_ORGANIZATION, uuid4())
    assert (await demo.status())["checked_in"] == 1
    async with world.db.session() as tx:
        assert (await tx.get(EventSession, UUID(first["session_id"]))).status == "FULL"
    monkeypatch.setattr(demo, "new_run", original)
    await demo.reset(DEMO_ORGANIZATION, uuid4())
    with pytest.raises(DomainError, match="PASS_INVALID"):
        await CheckInService(world.db).check_in(
            Actor(USERS[2]), UUID(first["session_id"]), token=credential.token
        )


async def test_reset_preserves_real_booking_pass_and_outbox(world, settings):
    from mesto_est.demo import DEMO_ORGANIZATION, Demo

    booked = await ParticipationService(world.db).execute(
        Command(Action.BOOK_SESSION, Actor(world.users[0]), world.session_id, uuid4())
    )
    async with world.db.session() as tx:
        credential = await tx.scalar(select(Pass).where(Pass.booking_id == booked.resource_id))
        messages = (
            await tx.scalars(
                select(NotificationOutbox).where(
                    NotificationOutbox.aggregate_id == booked.resource_id
                )
            )
        ).all()
        before = [(m.id, m.status, m.payload) for m in messages]
    demo = Demo(world.db, demo_settings(settings))
    await demo.seed()
    await demo.reset(DEMO_ORGANIZATION, uuid4())
    async with world.db.session() as tx:
        assert (await tx.get(Booking, booked.resource_id)).status == "CONFIRMED"
        assert (await tx.get(Pass, credential.id)).revoked_at is None
        after = (
            await tx.scalars(
                select(NotificationOutbox).where(
                    NotificationOutbox.aggregate_id == booked.resource_id
                )
            )
        ).all()
        assert before == [(m.id, m.status, m.payload) for m in after]


async def test_reset_fences_processing_notification(world, settings):
    from mesto_est.demo import DEMO_ORGANIZATION, Demo
    from mesto_est.messaging.queue import QueueStore

    demo = Demo(world.db, demo_settings(settings))
    first = await demo.seed()
    async with world.db.session() as tx:
        booking = await tx.scalar(
            select(Booking).where(Booking.session_id == UUID(first["session_id"]))
        )
    await ParticipationService(world.db).execute(
        Command(Action.CANCEL_BOOKING, Actor(booking.user_id), booking.id, uuid4())
    )
    queue = QueueStore(world.db)
    claim = await queue.claim(NotificationOutbox)
    assert claim is not None
    await demo.reset(DEMO_ORGANIZATION, uuid4())
    assert not await queue.finish(NotificationOutbox, claim, "SENT")
    async with world.db.session() as tx:
        message = await tx.get(NotificationOutbox, claim.id)
        assert message.status == "SUPPRESSED"
        assert message.claim_token is None and message.lease_until is None


async def test_reset_preserves_completed_history_and_revokes_passes(world, settings):
    from datetime import timedelta

    from mesto_est.demo import DEMO_ORGANIZATION, Demo

    demo = Demo(world.db, demo_settings(settings))
    first = await demo.seed()
    await demo.scenario()
    sid = UUID(first["session_id"])
    async with world.db.transaction() as tx:
        now = await tx.scalar(select(func.clock_timestamp()))
        event = await tx.get(EventSession, sid)
        event.starts_at = now - timedelta(hours=2)
        event.ends_at = now - timedelta(hours=1)
    await ParticipationService(world.db).complete_session(sid)
    await demo.reset(DEMO_ORGANIZATION, uuid4())
    async with world.db.session() as tx:
        assert (await tx.get(EventSession, sid)).status == "COMPLETED"
        credentials = (
            await tx.scalars(select(Pass).join(Booking).where(Booking.session_id == sid))
        ).all()
        assert len(credentials) == 2 and all(p.revoked_at for p in credentials)
