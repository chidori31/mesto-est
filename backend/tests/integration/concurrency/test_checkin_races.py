import asyncio

import pytest
from domain_helpers import invoke, rows
from race_helpers import blocked_by, command
from sqlalchemy import text

from mesto_est.auth.actor import Actor
from mesto_est.checkin.service import CheckInService
from mesto_est.models import AuditLog, Booking, CheckIn, Pass
from mesto_est.participation.contracts import DomainError
from mesto_est.participation.service import ParticipationService


class Gate:
    def __init__(self, db, hold=False):
        super().__init__(db)
        self.hold = hold
        self.acquired = asyncio.Event()
        self.attempted = asyncio.Event()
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


class AdmissionGate(Gate, CheckInService):
    pass


class BookingGate(Gate, ParticipationService):
    pass


async def overlap(world, leader, follower, first, second):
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
            return await asyncio.gather(*tasks, return_exceptions=True)
    finally:
        leader.release.set()
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


async def test_two_checkins_token_and_code_one_physical_admission(world):
    await invoke(world, "book_session")
    p = (await rows(world, Pass))[0]

    async def first(s):
        return await s.check_in(Actor(world.users[3]), world.session_id, token=p.token)

    async def second(s):
        return await s.check_in(Actor(world.users[3]), world.session_id, short_code=p.short_code)

    results = await overlap(
        world, AdmissionGate(world.db, True), AdmissionGate(world.db), first, second
    )
    assert [r["status"] for r in results] == ["CHECKED_IN", "ALREADY_CHECKED_IN"]
    assert results[0]["check_in"] == results[1]["check_in"]
    assert len(await rows(world, CheckIn)) == 1
    assert len([x for x in await rows(world, AuditLog) if x.event_type == "checked_in"]) == 1


@pytest.mark.parametrize("cancel_session", [False, True], ids=["booking", "session"])
@pytest.mark.parametrize("cancel_first", [False, True], ids=["checkin-first", "cancel-first"])
async def test_checkin_against_cancellation(world, cancel_first, cancel_session):
    booked = await invoke(world, "book_session")
    p = (await rows(world, Pass))[0]

    async def admit(s):
        return await s.check_in(Actor(world.users[3]), world.session_id, token=p.token)

    async def cancel(s):
        return await s.execute(
            command(
                world,
                "cancel_session" if cancel_session else "cancel_booking",
                user=3 if cancel_session else 0,
                target=world.session_id if cancel_session else booked.resource_id,
            )
        )

    if cancel_first:
        result = await overlap(
            world, BookingGate(world.db, True), AdmissionGate(world.db), cancel, admit
        )
        assert isinstance(result[1], DomainError) and result[1].code == "PASS_INVALID"
        assert not await rows(world, CheckIn)
    else:
        result = await overlap(
            world, AdmissionGate(world.db, True), BookingGate(world.db), admit, cancel
        )
        assert result[0]["status"] == "CHECKED_IN"
        if not cancel_session:
            assert isinstance(result[1], DomainError) and result[1].code == "ALREADY_CHECKED_IN"
        assert len(await rows(world, CheckIn)) == 1
    booking = (await rows(world, Booking))[0]
    assert booking.status == ("CANCELLED" if cancel_first or cancel_session else "CONFIRMED")
    assert bool((await rows(world, Pass))[0].revoked_at) == (cancel_first or cancel_session)


async def test_two_owner_issuance_requests_return_one_pass(world):
    async with world.db.transaction() as tx:
        booking = Booking(user_id=world.users[0], session_id=world.session_id)
        tx.add(booking)
        await tx.flush()

    async def issue(s):
        return await s.issue_for_owner(Actor(world.users[0]), booking.id)

    results = await overlap(
        world, AdmissionGate(world.db, True), AdmissionGate(world.db), issue, issue
    )
    assert results[0] == results[1]
    assert len(await rows(world, Pass)) == 1


@pytest.mark.parametrize("target", ["event_session", "organizer_membership"])
async def test_expiry_during_lock_wait_rechecks_decision_time(world, target):
    from domain_helpers import change

    await invoke(world, "book_session")
    p = (await rows(world, Pass))[0]
    await change(
        world,
        "UPDATE event_session SET starts_at=now()-interval '1 hour', "
        "ends_at=now()+interval '0.8 seconds'",
    )
    service = AdmissionGate(world.db)
    task = None
    try:
        async with world.db.transaction() as holder:
            pid = await holder.scalar(text("SELECT pg_backend_pid()"))
            await holder.execute(text(f"SELECT id FROM {target} FOR UPDATE"))
            task = asyncio.create_task(
                service.check_in(Actor(world.users[3]), world.session_id, token=p.token)
            )
            async with asyncio.timeout(2):
                await service.attempted.wait()
            await blocked_by(world.db, service.pid, pid)
            async with world.db.session() as timer:
                await timer.execute(text("SELECT pg_sleep(0.9)"))
        with pytest.raises(DomainError) as error:
            await task
        assert error.value.code == "PASS_INVALID"
        assert not await rows(world, CheckIn)
    finally:
        if task and not task.done():
            task.cancel()
        if task:
            await asyncio.gather(task, return_exceptions=True)


async def test_membership_revocation_commits_before_waiting_admission(world):
    await invoke(world, "book_session")
    p = (await rows(world, Pass))[0]
    service = AdmissionGate(world.db)
    task = None
    try:
        async with world.db.transaction() as holder:
            pid = await holder.scalar(text("SELECT pg_backend_pid()"))
            await holder.execute(text("UPDATE organizer_membership SET active=false"))
            task = asyncio.create_task(
                service.check_in(Actor(world.users[3]), world.session_id, token=p.token)
            )
            async with asyncio.timeout(2):
                await service.attempted.wait()
            await blocked_by(world.db, service.pid, pid)
        with pytest.raises(DomainError) as error:
            await task
        assert error.value.code == "FORBIDDEN"
        assert not await rows(world, CheckIn)
    finally:
        if task and not task.done():
            task.cancel()
        if task:
            await asyncio.gather(task, return_exceptions=True)
