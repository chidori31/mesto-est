from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from mesto_est.participation.contracts import DomainError
from mesto_est.participation.models import Booking, EventSession, Offer, WaitlistEntry
from mesto_est.participation.states import BookingStatus, OfferStatus, WaitlistStatus


@dataclass(frozen=True)
class Capacity:
    confirmed: int
    active_offers: int
    free: int


async def capacity(tx: AsyncSession, event: EventSession) -> Capacity:
    await tx.flush()
    confirmed = await tx.scalar(
        select(func.count())
        .select_from(Booking)
        .where(Booking.session_id == event.id, Booking.status == BookingStatus.CONFIRMED)
    )
    active = await tx.scalar(
        select(func.count())
        .select_from(Offer)
        .where(Offer.session_id == event.id, Offer.status == OfferStatus.ACTIVE)
    )
    free = event.capacity - confirmed - active
    if free < 0:
        raise DomainError("INVARIANT_VIOLATION")
    return Capacity(confirmed, active, free)


async def confirmed_booking(tx: AsyncSession, session_id: UUID, user_id: UUID):
    return await tx.scalar(
        select(Booking).where(
            Booking.session_id == session_id,
            Booking.user_id == user_id,
            Booking.status == BookingStatus.CONFIRMED,
        )
    )


async def active_entry(tx: AsyncSession, session_id: UUID, user_id: UUID):
    return await tx.scalar(
        select(WaitlistEntry).where(
            WaitlistEntry.session_id == session_id,
            WaitlistEntry.user_id == user_id,
            WaitlistEntry.status.in_([WaitlistStatus.WAITING, WaitlistStatus.OFFERED]),
        )
    )


async def next_waiter(tx: AsyncSession, session_id: UUID):
    return await tx.scalar(
        select(WaitlistEntry)
        .where(
            WaitlistEntry.session_id == session_id,
            WaitlistEntry.status == WaitlistStatus.WAITING,
        )
        .order_by(WaitlistEntry.joined_at, WaitlistEntry.queue_seq)
        .limit(1)
    )
