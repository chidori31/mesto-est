import hashlib
import json
from uuid import UUID, uuid4

from sqlalchemy import select, update

from mesto_est.audit import ResourceType
from mesto_est.auth.permissions import require_coordinator
from mesto_est.checkin.issuance import issue_pass
from mesto_est.db import Database
from mesto_est.logging import bind_log_context
from mesto_est.models import (
    Booking,
    CheckIn,
    CommandReceipt,
    EventSession,
    MaxUser,
    Offer,
    Pass,
    WaitlistEntry,
)
from mesto_est.participation.allocation import (
    Changes,
    allocate,
    expire_due,
    expired,
    project,
    terminate_offer,
)
from mesto_est.participation.contracts import Action, Command, DomainError, Result
from mesto_est.participation.locking import lock_session
from mesto_est.participation.queries import active_entry, capacity, confirmed_booking
from mesto_est.participation.states import BookingStatus, OfferStatus, SessionStatus, WaitlistStatus
from mesto_est.participation.transactions import retry_transaction

RESOURCE_MODELS = {
    ResourceType.SESSION: EventSession,
    ResourceType.BOOKING: Booking,
    ResourceType.WAITLIST_ENTRY: WaitlistEntry,
    ResourceType.OFFER: Offer,
}
TARGET_MODELS = {
    Action.BOOK_SESSION: EventSession,
    Action.JOIN_WAITLIST: EventSession,
    Action.CANCEL_SESSION: EventSession,
    Action.CANCEL_BOOKING: Booking,
    Action.LEAVE_WAITLIST: WaitlistEntry,
    Action.ACCEPT_OFFER: Offer,
    Action.DECLINE_OFFER: Offer,
}


def result_of(resource, *, created=False, code=None):
    kind = next(kind for kind, model in RESOURCE_MODELS.items() if isinstance(resource, model))
    return Result(kind, resource.id, resource.status.value, created, code)


class ParticipationService:
    """Session-serialized commands with atomic domain changes, events and receipts."""

    def __init__(self, database: Database, offer_ttl_seconds: int = 1200):
        if offer_ttl_seconds <= 0:
            raise ValueError("Offer TTL must be positive")
        self.database = database
        self.offer_ttl_seconds = offer_ttl_seconds

    async def _lock(self, tx, session_id):
        return await lock_session(tx, session_id)

    @retry_transaction
    async def execute(self, command: Command) -> Result:
        async with self.database.transaction() as tx:
            return await self.execute_in(tx, command)

    async def execute_in(self, tx, command: Command) -> Result:
        """Caller-owned UoW; caller must rollback/retry the whole transaction on DB errors."""
        if await tx.get(MaxUser, command.actor.user_id) is None:
            raise DomainError("AUTHENTICATION_REQUIRED", 401)
        model = TARGET_MODELS[command.action]
        if model is EventSession:
            session_id = command.target_id
        else:
            session_id = await tx.scalar(
                select(model.session_id).where(model.id == command.target_id)
            )
            if session_id is None:
                raise DomainError("NOT_FOUND", 404)
        event, now = await self._lock(tx, session_id)
        target = (
            event
            if model is EventSession
            else await tx.get(model, command.target_id, populate_existing=True)
        )
        if target is None or (
            model is not EventSession and target.user_id != command.actor.user_id
        ):
            raise DomainError("NOT_FOUND", 404)
        if command.action == Action.CANCEL_SESSION:
            await require_coordinator(tx, command.actor, event.organization_id)
        bind_log_context(
            action=command.action.value,
            actor_id=command.actor.user_id,
            session_id=event.id,
            command_id=command.command_id,
            correlation_id=command.correlation_id,
            **{model.__name__.replace("WaitlistEntry", "Entry").lower() + "_id": target.id},
        )
        request_hash = hashlib.sha256(
            json.dumps(
                {"action": command.action.value, "target_id": str(command.target_id)},
                sort_keys=True,
                separators=(",", ":"),
            ).encode()
        ).hexdigest()
        receipt = await tx.scalar(
            select(CommandReceipt).where(
                CommandReceipt.actor_id == command.actor.user_id,
                CommandReceipt.command_id == command.command_id,
            )
        )
        if receipt:
            if receipt.action != command.action.value or receipt.request_hash != request_hash:
                raise DomainError("IDEMPOTENCY_CONFLICT")
            resource = await tx.get(RESOURCE_MODELS[receipt.resource_type], receipt.resource_id)
            if resource is None:
                raise DomainError("NOT_FOUND", 404)
            code = None
            if isinstance(resource, Offer) and resource.status == OfferStatus.EXPIRED:
                code = "OFFER_EXPIRED"
            if isinstance(resource, EventSession) and command.action == Action.BOOK_SESSION:
                code = "NO_CAPACITY"
            return result_of(resource, code=code)
        changes = Changes(tx, event, now, command.actor.user_id, command.correlation_id)
        handler = {
            Action.BOOK_SESSION: self._book,
            Action.JOIN_WAITLIST: self._join,
            Action.LEAVE_WAITLIST: self._leave,
            Action.CANCEL_BOOKING: self._cancel_booking,
            Action.ACCEPT_OFFER: self._accept,
            Action.DECLINE_OFFER: self._decline,
            Action.CANCEL_SESSION: self._cancel_session,
        }[command.action]
        result = await handler(changes, target)
        await project(changes)
        tx.add(
            CommandReceipt(
                actor_id=command.actor.user_id,
                command_id=command.command_id,
                action=command.action.value,
                request_hash=request_hash,
                resource_type=result.resource_type,
                resource_id=result.resource_id,
            )
        )
        # Returning a conflict Result commits expiration/allocation; raising rolls back.
        return result

    def _participation_open(self, changes):
        if (
            changes.event.status not in {SessionStatus.OPEN, SessionStatus.FULL}
            or changes.now >= changes.event.starts_at
        ):
            raise DomainError("SESSION_CLOSED")

    async def _join(self, changes, target):
        self._participation_open(changes)
        if not target.waitlist_enabled:
            raise DomainError("WAITLIST_DISABLED")
        await expire_due(changes)
        booking = await confirmed_booking(changes.tx, target.id, changes.actor_id)
        if booking:
            return result_of(booking)
        entry = await active_entry(changes.tx, target.id, changes.actor_id)
        created = entry is None
        if created:
            entry = WaitlistEntry(
                id=uuid4(),
                session_id=target.id,
                user_id=changes.actor_id,
                status=WaitlistStatus.WAITING,
                joined_at=changes.now,
            )
            changes.tx.add(entry)
            changes.record("waitlist_joined", entry)
        await allocate(changes, self.offer_ttl_seconds)
        return result_of(entry, created=created)

    async def _book(self, changes, target):
        self._participation_open(changes)
        booking = await confirmed_booking(changes.tx, target.id, changes.actor_id)
        if booking:
            return result_of(booking)
        if await active_entry(changes.tx, target.id, changes.actor_id):
            raise DomainError("WAITLIST_ACTIVE")
        await allocate(changes, self.offer_ttl_seconds)
        if (await capacity(changes.tx, target)).free == 0:
            return result_of(target, code="NO_CAPACITY")
        booking = Booking(
            id=uuid4(),
            session_id=target.id,
            user_id=changes.actor_id,
            status=BookingStatus.CONFIRMED,
        )
        changes.tx.add(booking)
        await issue_pass(changes.tx, booking.id)
        changes.record("booking_confirmed", booking, booking.user_id)
        return result_of(booking, created=True)

    async def _leave(self, changes, entry):
        if entry.status not in {WaitlistStatus.WAITING, WaitlistStatus.OFFERED}:
            return result_of(entry)
        if entry.status == WaitlistStatus.OFFERED:
            offer = await changes.tx.scalar(
                select(Offer).where(Offer.waitlist_entry_id == entry.id)
            )
            if offer is None:
                raise DomainError("INVARIANT_VIOLATION")
            await terminate_offer(changes, offer, OfferStatus.CANCELLED, "left")
        else:
            changes.move(entry, WaitlistStatus.LEFT, "waitlist_left")
            entry.left_reason = "left"
        await allocate(changes, self.offer_ttl_seconds)
        return result_of(entry)

    async def _revoke(self, changes, booking):
        await changes.tx.execute(
            update(Pass)
            .where(Pass.booking_id == booking.id, Pass.revoked_at.is_(None))
            .values(revoked_at=changes.now)
        )

    async def _cancel_booking(self, changes, booking):
        if booking.status == BookingStatus.CANCELLED:
            return result_of(booking)
        if (
            changes.event.status not in {SessionStatus.OPEN, SessionStatus.FULL}
            or changes.now >= changes.event.ends_at
        ):
            raise DomainError("SESSION_CLOSED")
        checked = await changes.tx.scalar(
            select(CheckIn.id).join(Pass).where(Pass.booking_id == booking.id)
        )
        if checked:
            raise DomainError("ALREADY_CHECKED_IN")
        booking.cancelled_at = changes.now
        booking.cancellation_reason = "owner_cancelled"
        changes.move(booking, BookingStatus.CANCELLED, "booking_cancelled", booking.user_id)
        await self._revoke(changes, booking)
        await allocate(changes, self.offer_ttl_seconds)
        return result_of(booking)

    async def _accept(self, changes, offer):
        if offer.status == OfferStatus.ACCEPTED:
            booking = await changes.tx.scalar(
                select(Booking).where(Booking.source_offer_id == offer.id)
            )
            if booking is None:
                raise DomainError("INVARIANT_VIOLATION")
            return result_of(booking)
        if changes.event.status not in {SessionStatus.OPEN, SessionStatus.FULL}:
            raise DomainError("SESSION_CLOSED")
        if offer.status == OfferStatus.EXPIRED:
            raise DomainError("OFFER_EXPIRED")
        if offer.status != OfferStatus.ACTIVE:
            raise DomainError("OFFER_NOT_ACTIVE")
        if expired(offer.expires_at, changes.now) or changes.now >= changes.event.starts_at:
            await terminate_offer(changes, offer, OfferStatus.EXPIRED, "expired")
            await allocate(changes, self.offer_ttl_seconds)
            return result_of(offer, code="OFFER_EXPIRED")
        current = await capacity(changes.tx, changes.event)
        if current.confirmed >= changes.event.capacity:
            raise DomainError("NO_CAPACITY")
        entry = await changes.tx.get(WaitlistEntry, offer.waitlist_entry_id)
        if entry.status != WaitlistStatus.OFFERED:
            raise DomainError("INVARIANT_VIOLATION")
        if await confirmed_booking(changes.tx, changes.event.id, offer.user_id):
            raise DomainError("INVARIANT_VIOLATION")
        offer.accepted_at = changes.now
        changes.move(offer, OfferStatus.ACCEPTED, "offer_accepted")
        changes.move(entry, WaitlistStatus.FULFILLED, "waitlist_fulfilled")
        booking = Booking(
            id=uuid4(),
            session_id=offer.session_id,
            user_id=offer.user_id,
            source_offer_id=offer.id,
            status=BookingStatus.CONFIRMED,
        )
        changes.tx.add(booking)
        await issue_pass(changes.tx, booking.id)
        changes.record("booking_confirmed", booking, booking.user_id)
        await allocate(changes, self.offer_ttl_seconds)
        return result_of(booking)

    async def _decline(self, changes, offer):
        if offer.status == OfferStatus.DECLINED:
            return result_of(offer)
        if offer.status != OfferStatus.ACTIVE:
            raise DomainError(
                "OFFER_EXPIRED" if offer.status == OfferStatus.EXPIRED else "OFFER_NOT_ACTIVE"
            )
        if changes.event.status not in {SessionStatus.OPEN, SessionStatus.FULL}:
            raise DomainError("SESSION_CLOSED")
        due = expired(offer.expires_at, changes.now) or changes.now >= changes.event.starts_at
        await terminate_offer(
            changes,
            offer,
            OfferStatus.EXPIRED if due else OfferStatus.DECLINED,
            "expired" if due else "declined",
        )
        await allocate(changes, self.offer_ttl_seconds)
        return result_of(offer, code="OFFER_EXPIRED" if due else None)

    async def _close_entries(self, changes, reason):
        active = (
            await changes.tx.scalars(
                select(Offer).where(
                    Offer.session_id == changes.event.id, Offer.status == OfferStatus.ACTIVE
                )
            )
        ).all()
        for offer in active:
            await terminate_offer(changes, offer, OfferStatus.CANCELLED, reason)
        waiting = (
            await changes.tx.scalars(
                select(WaitlistEntry).where(
                    WaitlistEntry.session_id == changes.event.id,
                    WaitlistEntry.status == WaitlistStatus.WAITING,
                )
            )
        ).all()
        for entry in waiting:
            changes.move(entry, WaitlistStatus.LEFT, "waitlist_left", entry.user_id)
            entry.left_reason = reason

    async def _cancel_session(self, changes, event):
        if event.status == SessionStatus.CANCELLED:
            return result_of(event)
        if event.status == SessionStatus.COMPLETED:
            raise DomainError("SESSION_CLOSED")
        bookings = (
            await changes.tx.scalars(
                select(Booking).where(
                    Booking.session_id == event.id, Booking.status == BookingStatus.CONFIRMED
                )
            )
        ).all()
        for booking in bookings:
            booking.cancelled_at = changes.now
            booking.cancellation_reason = "session_cancelled"
            changes.move(booking, BookingStatus.CANCELLED, "booking_cancelled", booking.user_id)
            await self._revoke(changes, booking)
        await self._close_entries(changes, "session_cancelled")
        changes.move(event, SessionStatus.CANCELLED, "event_cancelled")
        return result_of(event)

    @retry_transaction
    async def expire_offers(self, session_id: UUID, *, correlation_id: UUID | None = None) -> None:
        async with self.database.transaction() as tx:
            event, now = await self._lock(tx, session_id)
            changes = Changes(tx, event, now, None, correlation_id or uuid4())
            await allocate(changes, self.offer_ttl_seconds)

    @retry_transaction
    async def complete_session(self, session_id: UUID) -> None:
        async with self.database.transaction() as tx:
            event, now = await self._lock(tx, session_id)
            if event.status in {SessionStatus.COMPLETED, SessionStatus.CANCELLED}:
                return
            if event.status == SessionStatus.DRAFT or now < event.ends_at:
                raise DomainError("SESSION_NOT_ENDED")
            changes = Changes(tx, event, now, None, uuid4())
            await expire_due(changes)
            await self._close_entries(changes, "session_completed")
            changes.move(event, SessionStatus.COMPLETED, "session_completed")
            await project(changes)
