"""Owner-scoped read models. Mutations remain exclusively in ParticipationService."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import exists, func, or_, select, text

from mesto_est.audit import ResourceType
from mesto_est.models import Booking, EventSession, Offer, Venue, WaitlistEntry
from mesto_est.participation.contracts import DomainError
from mesto_est.participation.queries import active_entry, capacity, confirmed_booking

MODELS = {
    ResourceType.BOOKING: Booking,
    ResourceType.OFFER: Offer,
    ResourceType.WAITLIST_ENTRY: WaitlistEntry,
    ResourceType.SESSION: EventSession,
}


@dataclass(frozen=True)
class ParticipationView:
    session_id: UUID
    title: str
    state: str
    resource_id: UUID
    timezone: str
    starts_at: datetime
    venue: str
    deadline: datetime | None = None
    offer_id: UUID | None = None
    can_book: bool = False
    can_join: bool = False
    can_cancel: bool = False


class ParticipationReader:
    def __init__(self, database):
        self.database = database

    async def _session(self, tx, session_id):
        await tx.execute(text("SET LOCAL lock_timeout = '2s'"))
        event = await tx.scalar(
            select(EventSession)
            .where(EventSession.id == session_id)
            .with_for_update(read=True)
            .execution_options(populate_existing=True)
        )
        if event is None or event.status == "DRAFT":
            raise DomainError("NOT_FOUND", 404)
        return event

    async def session(self, actor, session_id):
        async with self.database.transaction() as tx:
            event = await self._session(tx, session_id)
            target = await confirmed_booking(tx, event.id, actor.user_id)
            if target is None:
                target = await active_entry(tx, event.id, actor.user_id)
            return await self._view(tx, event, target)

    async def resource(self, actor, kind, resource_id):
        if kind == ResourceType.SESSION:
            return await self.session(actor, resource_id)
        model = MODELS[kind]
        async with self.database.transaction() as tx:
            session_id = await tx.scalar(select(model.session_id).where(model.id == resource_id))
            if session_id is None:
                raise DomainError("NOT_FOUND", 404)
            event = await self._session(tx, session_id)
            target = await tx.get(model, resource_id, populate_existing=True)
            if target is None or target.user_id != actor.user_id:
                raise DomainError("NOT_FOUND", 404)
            return await self._view(tx, event, target)

    async def mine(self, actor):
        async with self.database.session() as tx:
            ids = (
                await tx.scalars(
                    select(EventSession.id)
                    .where(
                        or_(
                            exists().where(
                                Booking.session_id == EventSession.id,
                                Booking.user_id == actor.user_id,
                            ),
                            exists().where(
                                WaitlistEntry.session_id == EventSession.id,
                                WaitlistEntry.user_id == actor.user_id,
                            ),
                        ),
                        EventSession.status != "DRAFT",
                    )
                    .order_by(EventSession.starts_at.desc(), EventSession.id)
                    .limit(10)
                )
            ).all()
        return [await self.session(actor, session_id) for session_id in ids]

    async def _view(self, tx, event, target):
        now = await tx.scalar(select(func.clock_timestamp()))
        venue = await tx.get(Venue, event.venue_id)
        room = await capacity(tx, event)
        open_for_booking = event.status in {"OPEN", "FULL"} and now < event.starts_at
        fields = dict(
            session_id=event.id,
            title=event.title,
            timezone=venue.timezone,
            starts_at=event.starts_at,
            venue=venue.name,
            resource_id=event.id,
        )
        if event.status in {"CANCELLED", "COMPLETED"}:
            return ParticipationView(**fields, state="SESSION_" + event.status)
        if target is None:
            state = "AVAILABLE" if room.free > 0 else "FULL"
            return ParticipationView(
                **fields,
                state=state if open_for_booking else "CLOSED",
                can_book=open_for_booking and room.free > 0,
                can_join=open_for_booking and event.waitlist_enabled,
            )
        fields["resource_id"] = target.id
        if isinstance(target, Booking):
            return ParticipationView(
                **fields,
                state="BOOKING_" + target.status,
                can_cancel=target.status == "CONFIRMED" and now < event.ends_at,
            )
        offer = (
            target
            if isinstance(target, Offer)
            else await tx.scalar(select(Offer).where(Offer.waitlist_entry_id == target.id))
        )
        if offer is not None and offer.status == "ACCEPTED":
            booking = await tx.scalar(select(Booking).where(Booking.source_offer_id == offer.id))
            if booking is None:
                raise DomainError("INVARIANT_VIOLATION")
            return await self._view(tx, event, booking)
        if offer is not None and (isinstance(target, Offer) or target.status == "OFFERED"):
            valid = offer.status == "ACTIVE" and now < min(offer.expires_at, event.starts_at)
            state = (
                "OFFERED"
                if valid
                else "OFFER_" + ("EXPIRED" if offer.status == "ACTIVE" else offer.status)
            )
            return ParticipationView(
                **fields,
                state=state,
                offer_id=offer.id,
                deadline=offer.expires_at,
                can_join=state == "OFFER_EXPIRED" and open_for_booking and event.waitlist_enabled,
            )
        return ParticipationView(**fields, state="WAITLIST_" + target.status)
