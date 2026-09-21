from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from mesto_est.models import (
    AuditLog,
    Booking,
    EventSession,
    NotificationOutbox,
    Offer,
    WaitlistEntry,
)
from mesto_est.participation.contracts import DomainError
from mesto_est.participation.queries import capacity, confirmed_booking, next_waiter
from mesto_est.participation.states import (
    BookingStatus,
    OfferStatus,
    SessionStatus,
    WaitlistStatus,
    transition,
)


@dataclass
class Changes:
    tx: AsyncSession
    event: EventSession
    now: datetime
    actor_id: UUID | None
    correlation_id: UUID

    def record(self, event_type: str, resource, recipient: UUID | None = None):
        self.tx.add(
            AuditLog(
                event_type=event_type,
                aggregate_id=resource.id,
                actor_id=self.actor_id,
                correlation_id=self.correlation_id,
                occurred_at=self.now,
                details={"session_id": str(self.event.id)},
            )
        )
        if recipient is not None:
            self.tx.add(
                NotificationOutbox(
                    kind=event_type,
                    aggregate_id=resource.id,
                    recipient_user_id=recipient,
                    dedupe_key=f"{event_type}:{resource.id}",
                    next_attempt_at=self.now,
                    payload={
                        "correlation_id": str(self.correlation_id),
                        "session_id": str(self.event.id),
                    },
                )
            )

    def move(self, resource, target, event_type: str, recipient: UUID | None = None):
        resource.status = transition(resource.status, target)
        resource.updated_at = self.now
        self.record(event_type, resource, recipient)


def expired(expires_at: datetime, decision_time: datetime) -> bool:
    return decision_time >= expires_at


async def terminate_offer(changes: Changes, offer: Offer, target: OfferStatus, reason: str):
    entry = await changes.tx.get(WaitlistEntry, offer.waitlist_entry_id)
    if offer.status != OfferStatus.ACTIVE or entry.status != WaitlistStatus.OFFERED:
        raise DomainError("INVARIANT_VIOLATION")
    changes.move(offer, target, f"offer_{target.value.lower()}", offer.user_id)
    changes.move(entry, WaitlistStatus.LEFT, "waitlist_left")
    entry.left_reason = reason


async def expire_due(changes: Changes):
    offers = (
        await changes.tx.scalars(
            select(Offer)
            .where(
                Offer.session_id == changes.event.id,
                Offer.status == OfferStatus.ACTIVE,
                Offer.expires_at <= changes.now,
            )
            .order_by(Offer.expires_at, Offer.id)
        )
    ).all()
    for offer in offers:
        await terminate_offer(changes, offer, OfferStatus.EXPIRED, "expired")


async def project(changes: Changes):
    remaining = await capacity(changes.tx, changes.event)
    incompatible = await changes.tx.scalar(
        select(Booking.id)
        .join(
            WaitlistEntry,
            and_(
                Booking.session_id == WaitlistEntry.session_id,
                Booking.user_id == WaitlistEntry.user_id,
            ),
        )
        .where(
            Booking.session_id == changes.event.id,
            Booking.status == BookingStatus.CONFIRMED,
            WaitlistEntry.status.in_([WaitlistStatus.WAITING, WaitlistStatus.OFFERED]),
        )
        .limit(1)
    )
    if incompatible:
        raise DomainError("INVARIANT_VIOLATION")
    if changes.event.status in {SessionStatus.OPEN, SessionStatus.FULL}:
        target = SessionStatus.FULL if remaining.free == 0 else SessionStatus.OPEN
        if changes.event.status != target:
            changes.move(changes.event, target, f"session_{target.value.lower()}")


async def allocate(changes: Changes, ttl_seconds: int):
    """Called only inside the session transaction. No scheduling or transport IO."""
    await expire_due(changes)
    event = changes.event
    if (
        event.status in {SessionStatus.OPEN, SessionStatus.FULL}
        and event.waitlist_enabled
        and changes.now < event.starts_at
    ):
        while (await capacity(changes.tx, event)).free > 0:
            entry = await next_waiter(changes.tx, event.id)
            if entry is None:
                break
            if await confirmed_booking(changes.tx, event.id, entry.user_id):
                raise DomainError("INVARIANT_VIOLATION")
            changes.move(entry, WaitlistStatus.OFFERED, "waitlist_offered")
            offer = Offer(
                id=uuid4(),
                session_id=event.id,
                user_id=entry.user_id,
                waitlist_entry_id=entry.id,
                status=OfferStatus.ACTIVE,
                created_at=changes.now,
                expires_at=min(changes.now + timedelta(seconds=ttl_seconds), event.starts_at),
            )
            changes.tx.add(offer)
            changes.record("offer_created", offer, offer.user_id)
    await project(changes)
