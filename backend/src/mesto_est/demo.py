"""Offline rehearsal CLI. No deletion, auth bypass, or external message delivery."""

import argparse
import asyncio
import json
from datetime import timedelta
from uuid import UUID, uuid4, uuid5

from sqlalchemy import func, select, text, update

from mesto_est.auth.actor import Actor
from mesto_est.checkin.service import CheckInService
from mesto_est.db import Database
from mesto_est.models import (
    AuditLog,
    Booking,
    CheckIn,
    EventSession,
    MaxUser,
    NotificationOutbox,
    Offer,
    Organization,
    OrganizerMembership,
    Pass,
    Venue,
    WaitlistEntry,
)
from mesto_est.participation.contracts import Action, Command
from mesto_est.participation.service import ParticipationService
from mesto_est.settings import Settings

NAMESPACE = UUID("772718b8-0b12-4bc1-9a08-47bb01d437e0")
DEMO_ORGANIZATION = uuid5(NAMESPACE, "organization")
VENUE = uuid5(NAMESPACE, "venue")
USERS = [uuid5(NAMESPACE, name) for name in ("user-a", "user-b", "coordinator")]


class Demo:
    def __init__(self, database, settings):
        self.db = database
        self.settings = settings
        self.service = ParticipationService(database, settings.offer_ttl_seconds)

    def guard(self):
        if not self.settings.demo_mode or self.settings.app_env != "development":
            raise ValueError("DEMO_DISABLED")

    async def lock(self, tx):
        self.guard()
        await tx.execute(text("SET LOCAL lock_timeout = '2s'"))
        # Administrative singleton only. Normal domain commands still lock EventSession.
        await tx.execute(text("SELECT pg_advisory_xact_lock(772718, 11)"))

    async def validate(self, tx):
        org = await tx.get(Organization, DEMO_ORGANIZATION)
        if org is None or not org.is_demo:
            raise ValueError("DEMO_ORGANIZATION_REQUIRED")
        events = (
            await tx.scalars(
                select(EventSession)
                .where(EventSession.organization_id == org.id)
                .order_by(EventSession.id)
                .with_for_update()
            )
        ).all()
        if any(not event.is_demo for event in events):
            raise ValueError("NON_DEMO_SESSION_IN_SCOPE")
        venue = await tx.get(Venue, VENUE)
        if venue is None or venue.organization_id != org.id:
            raise ValueError("DEMO_VENUE_REQUIRED")
        return org, events

    @staticmethod
    def identity(run):
        return {
            "organization_id": str(DEMO_ORGANIZATION),
            "run_id": str(run),
            "session_id": str(uuid5(run, "session")),
        }

    async def seed(self):
        async with self.db.transaction() as tx:
            await self.lock(tx)
            existing = await tx.get(Organization, DEMO_ORGANIZATION)
            if existing:
                org, events = await self.validate(tx)
                if org.demo_run_id is None or not any(
                    e.id == uuid5(org.demo_run_id, "session") and e.demo_run_id == org.demo_run_id
                    for e in events
                ):
                    raise ValueError("DEMO_RUN_MISSING")
                return self.identity(org.demo_run_id)
            # Fail closed on identity collisions; never adopt or modify real MAX users.
            for i, user_id in enumerate(USERS):
                if await tx.scalar(
                    select(MaxUser.id).where(
                        (MaxUser.id == user_id) | (MaxUser.max_user_id == 900000000001 + i)
                    )
                ):
                    raise ValueError("DEMO_IDENTITY_COLLISION")
                tx.add(MaxUser(id=user_id, max_user_id=900000000001 + i))
            org = Organization(id=DEMO_ORGANIZATION, name="Парки Казани — DEMO", is_demo=True)
            tx.add(org)
            await tx.flush()
            tx.add(
                Venue(
                    id=VENUE,
                    organization_id=org.id,
                    name="Творческий павильон — DEMO",
                    address="Казань — DEMO",
                )
            )
            tx.add(OrganizerMembership(organization_id=org.id, user_id=USERS[2]))
            await tx.flush()
            return await self.new_run(tx, org, uuid4())

    async def new_run(self, tx, org, run):
        now = await tx.scalar(select(func.clock_timestamp()))
        session_id = uuid5(run, "session")
        tx.add(
            EventSession(
                id=session_id,
                organization_id=org.id,
                venue_id=VENUE,
                title="Гончарный мастер-класс",
                capacity=1,
                status="OPEN",
                is_demo=True,
                demo_run_id=run,
                starts_at=now + timedelta(days=1),
                ends_at=now + timedelta(days=1, hours=1),
                instructions="DEMO. Покажите QR или короткий код координатору.",
            )
        )
        org.demo_run_id = run
        await tx.flush()
        for action, user in [(Action.BOOK_SESSION, USERS[0]), (Action.JOIN_WAITLIST, USERS[1])]:
            await self.service.execute_in(
                tx, Command(action, Actor(user), session_id, uuid5(run, action.value))
            )
        tx.add(
            AuditLog(
                event_type="demo_run_created",
                aggregate_id=org.id,
                correlation_id=run,
                details=self.identity(run),
            )
        )
        return self.identity(run)

    async def reset(self, organization_id, run_id):
        self.guard()
        if organization_id != DEMO_ORGANIZATION:
            raise ValueError("EXPLICIT_DEMO_ORGANIZATION_REQUIRED")
        async with self.db.transaction() as tx:
            await self.lock(tx)
            org, events = await self.validate(tx)
            previous = await tx.scalar(
                select(AuditLog).where(
                    AuditLog.aggregate_id == org.id,
                    AuditLog.event_type == "demo_run_created",
                    AuditLog.correlation_id == run_id,
                )
            )
            if previous:
                return self.identity(run_id)
            ids = [event.id for event in events]
            for event in events:
                if event.status not in {"CANCELLED", "COMPLETED"}:
                    await self.service.execute_in(
                        tx,
                        Command(
                            Action.CANCEL_SESSION,
                            Actor(USERS[2]),
                            event.id,
                            uuid5(run_id, str(event.id)),
                        ),
                    )
            booking_ids = list(
                await tx.scalars(select(Booking.id).where(Booking.session_id.in_(ids)))
            )
            resource_ids = [*ids, *booking_ids]
            for model in (Offer, WaitlistEntry):
                resource_ids.extend(
                    await tx.scalars(select(model.id).where(model.session_id.in_(ids)))
                )
            resource_ids.extend(
                await tx.scalars(select(Pass.id).where(Pass.booking_id.in_(booking_ids)))
            )
            await tx.execute(
                update(Pass)
                .where(Pass.booking_id.in_(booking_ids), Pass.revoked_at.is_(None))
                .values(revoked_at=func.clock_timestamp())
            )
            await tx.execute(
                update(NotificationOutbox)
                .where(
                    NotificationOutbox.aggregate_id.in_(resource_ids),
                    NotificationOutbox.status.in_(["PENDING", "PROCESSING"]),
                )
                .values(
                    status="SUPPRESSED",
                    claim_token=None,
                    lease_until=None,
                    last_error_code="DEMO_RESET",
                )
            )
            return await self.new_run(tx, org, run_id)

    async def status(self):
        self.guard()
        async with self.db.transaction() as tx:
            await self.lock(tx)
            org, _ = await self.validate(tx)
            result = self.identity(org.demo_run_id)
            sid = UUID(result["session_id"])
            for key, model, predicate in [
                ("confirmed", Booking, Booking.status == "CONFIRMED"),
                ("waiting", WaitlistEntry, WaitlistEntry.status == "WAITING"),
                ("active_offers", Offer, Offer.status == "ACTIVE"),
            ]:
                result[key] = await tx.scalar(
                    select(func.count())
                    .select_from(model)
                    .where(model.session_id == sid, predicate)
                )
            result["checked_in"] = await tx.scalar(
                select(func.count())
                .select_from(CheckIn)
                .join(Pass, CheckIn.pass_id == Pass.id)
                .join(Booking, Pass.booking_id == Booking.id)
                .where(Booking.session_id == sid)
            )
            return result

    async def scenario(self):
        """Real domain commands with real PostgreSQL; no synthetic MAX success."""
        state = await self.status()
        sid, run = UUID(state["session_id"]), UUID(state["run_id"])
        async with self.db.session() as tx:
            booking = await tx.scalar(
                select(Booking).where(Booking.session_id == sid, Booking.user_id == USERS[0])
            )
        await self.service.execute(
            Command(
                Action.CANCEL_BOOKING, Actor(USERS[0]), booking.id, uuid5(run, "scenario-cancel")
            )
        )
        async with self.db.session() as tx:
            offer = await tx.scalar(
                select(Offer).where(Offer.session_id == sid, Offer.user_id == USERS[1])
            )
        if offer is None:
            raise ValueError("SCENARIO_REQUIRES_FRESH_SEED")
        command = Command(Action.ACCEPT_OFFER, Actor(USERS[1]), offer.id, uuid5(run, "accept"))
        await self.service.execute(command)
        await self.service.execute(command)  # Retry after commit.
        async with self.db.session() as tx:
            credential = await tx.scalar(
                select(Pass)
                .join(Booking)
                .where(Booking.session_id == sid, Booking.user_id == USERS[1])
            )
        service = CheckInService(self.db)
        first = await service.check_in(Actor(USERS[2]), sid, short_code=credential.short_code)
        second = await service.check_in(Actor(USERS[2]), sid, token=credential.token)
        result = await self.status()
        result["duplicate_checkin_reused"] = first["check_in"]["id"] == second["check_in"]["id"]
        if not (
            result["confirmed"] == result["checked_in"] == 1
            and result["active_offers"] == 0
            and result["duplicate_checkin_reused"]
        ):
            raise ValueError("SCENARIO_INVARIANT_FAILED")
        return result


async def run(args):
    settings = Settings()
    database = Database(settings)
    try:
        demo = Demo(database, settings)
        if args.command == "reset":
            return await demo.reset(args.organization, args.run_id or uuid4())
        return await getattr(demo, args.command)()
    finally:
        await database.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("seed", "status", "scenario"):
        commands.add_parser(name)
    reset = commands.add_parser("reset")
    reset.add_argument("--organization", type=UUID, required=True)
    reset.add_argument("--run-id", type=UUID)
    args = parser.parse_args()
    try:
        result = asyncio.run(run(args))
    except Exception:
        print(
            json.dumps(
                {"error": "DEMO_COMMAND_FAILED", "hint": "Check demo guards and DB readiness"}
            )
        )
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
