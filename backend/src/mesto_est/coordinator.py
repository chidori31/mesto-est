"""Organization-scoped coordinator API. Existing participation owns cancellation."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import func, literal, select, union_all
from sqlalchemy.dialects.postgresql import insert

from mesto_est.auth.actor import Actor
from mesto_est.auth.dependencies import get_actor
from mesto_est.auth.permissions import require_coordinator
from mesto_est.logging import correlation_id
from mesto_est.models import (
    AuditLog,
    Booking,
    CheckIn,
    EventSession,
    Offer,
    Organization,
    OrganizerMembership,
    Pass,
    Venue,
    WaitlistEntry,
)
from mesto_est.participation.contracts import DomainError
from mesto_est.participation.locking import lock_session

router = APIRouter(prefix="/api/admin", tags=["coordinator"])
Identity = Annotated[Actor, Depends(get_actor)]
Offset = Annotated[int, Query(ge=0, le=100000)]


class SessionInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    id: UUID
    venue_id: UUID
    title: str = Field(min_length=1, max_length=200)
    capacity: int = Field(strict=True, gt=0, le=10000)
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    instructions: str = Field(default="", max_length=2000)
    waitlist_enabled: bool = Field(default=True, strict=True)

    @model_validator(mode="after")
    def ordered_times(self):
        if self.ends_at <= self.starts_at:
            raise ValueError("end must follow start")
        return self


def count(model, *conditions):
    return (
        select(func.count())
        .select_from(model)
        .where(*conditions)
        .correlate(EventSession)
        .scalar_subquery()
    )


def summaries():
    """All counters share one PostgreSQL statement snapshot, without join fan-out."""
    return select(
        EventSession.id,
        EventSession.title,
        EventSession.capacity,
        EventSession.status,
        EventSession.starts_at,
        EventSession.ends_at,
        EventSession.instructions,
        EventSession.waitlist_enabled,
        EventSession.is_demo,
        Venue.name.label("venue"),
        Venue.address,
        Venue.timezone,
        count(Booking, Booking.session_id == EventSession.id, Booking.status == "CONFIRMED").label(
            "confirmed"
        ),
        count(
            WaitlistEntry,
            WaitlistEntry.session_id == EventSession.id,
            WaitlistEntry.status.in_(["WAITING", "OFFERED"]),
        ).label("waitlisted"),
        count(Offer, Offer.session_id == EventSession.id, Offer.status == "ACTIVE").label(
            "active_offers"
        ),
        count(Offer, Offer.session_id == EventSession.id, Offer.status == "ACCEPTED").label(
            "offers_accepted"
        ),
        count(Offer, Offer.session_id == EventSession.id, Offer.status == "EXPIRED").label(
            "offers_expired"
        ),
        select(func.count())
        .select_from(CheckIn)
        .join(Pass)
        .join(Booking)
        .where(Booking.session_id == EventSession.id)
        .correlate(EventSession)
        .scalar_subquery()
        .label("checked_in"),
    ).join(Venue, Venue.id == EventSession.venue_id)


async def authorize_session(tx, actor, session_id):
    event = await tx.get(EventSession, session_id)
    if event is None:
        raise DomainError("NOT_FOUND", 404)
    await require_coordinator(tx, actor, event.organization_id)
    return event


@router.get("/organizations")
async def organizations(request: Request, response: Response, actor: Identity):
    response.headers["Cache-Control"] = "no-store"
    async with request.app.state.database.transaction() as tx:
        result = await tx.execute(
            select(Organization.id, Organization.name, Organization.is_demo)
            .join(OrganizerMembership, OrganizerMembership.organization_id == Organization.id)
            .where(
                OrganizerMembership.user_id == actor.user_id,
                OrganizerMembership.active.is_(True),
                OrganizerMembership.role == "COORDINATOR",
            )
            .order_by(Organization.name, Organization.id)
        )
        return {"items": [dict(row) for row in result.mappings()]}


@router.get("/organizations/{organization_id}/venues")
async def venues(organization_id: UUID, request: Request, response: Response, actor: Identity):
    response.headers["Cache-Control"] = "no-store"
    async with request.app.state.database.transaction() as tx:
        await require_coordinator(tx, actor, organization_id)
        result = await tx.execute(
            select(Venue.id, Venue.name, Venue.address, Venue.timezone)
            .where(Venue.organization_id == organization_id)
            .order_by(Venue.name, Venue.id)
        )
        return {"items": [dict(row) for row in result.mappings()]}


@router.get("/organizations/{organization_id}/sessions")
async def sessions(
    organization_id: UUID, request: Request, response: Response, actor: Identity, offset: Offset = 0
):
    response.headers["Cache-Control"] = "no-store"
    async with request.app.state.database.transaction() as tx:
        await require_coordinator(tx, actor, organization_id)
        result = (
            (
                await tx.execute(
                    summaries()
                    .where(EventSession.organization_id == organization_id)
                    .order_by(EventSession.starts_at.desc(), EventSession.id)
                    .offset(offset)
                    .limit(21)
                )
            )
            .mappings()
            .all()
        )
        return {"items": [dict(row) for row in result[:20]], "has_more": len(result) > 20}


@router.get("/sessions/{session_id}")
async def detail(session_id: UUID, request: Request, response: Response, actor: Identity):
    response.headers["Cache-Control"] = "no-store"
    async with request.app.state.database.transaction() as tx:
        await authorize_session(tx, actor, session_id)
        return dict(
            (await tx.execute(summaries().where(EventSession.id == session_id))).mappings().one()
        )


@router.get("/sessions/{session_id}/participants")
async def participants(
    session_id: UUID, request: Request, response: Response, actor: Identity, offset: Offset = 0
):
    response.headers["Cache-Control"] = "no-store"
    async with request.app.state.database.transaction() as tx:
        await authorize_session(tx, actor, session_id)
        checked = (
            select(CheckIn.checked_at)
            .join(Pass)
            .where(Pass.booking_id == Booking.id)
            .scalar_subquery()
        )
        bookings = select(
            Booking.id,
            literal("booking").label("kind"),
            Booking.status.label("booking_status"),
            literal(None).label("waitlist_status"),
            checked.label("checked_at"),
            Booking.created_at.label("created_at"),
        ).where(Booking.session_id == session_id)
        waiting = select(
            WaitlistEntry.id,
            literal("waitlist"),
            literal(None),
            WaitlistEntry.status,
            literal(None),
            WaitlistEntry.joined_at,
        ).where(
            WaitlistEntry.session_id == session_id, WaitlistEntry.status.in_(["WAITING", "OFFERED"])
        )
        entries = union_all(bookings, waiting).subquery()
        result = (
            (
                await tx.execute(
                    select(entries)
                    .order_by(entries.c.created_at, entries.c.id)
                    .offset(offset)
                    .limit(21)
                )
            )
            .mappings()
            .all()
        )
        return {"items": [dict(row) for row in result[:20]], "has_more": len(result) > 20}


@router.post("/organizations/{organization_id}/sessions")
async def create_session(
    organization_id: UUID,
    payload: SessionInput,
    request: Request,
    response: Response,
    actor: Identity,
):
    response.headers["Cache-Control"] = "no-store"
    async with request.app.state.database.transaction() as tx:
        await require_coordinator(tx, actor, organization_id)
        venue = await tx.get(Venue, payload.venue_id)
        if venue is None or venue.organization_id != organization_id:
            raise DomainError("FORBIDDEN", 403)
        values = payload.model_dump()
        existing = await tx.get(EventSession, payload.id)
        if existing is None:
            if payload.starts_at <= await tx.scalar(select(func.clock_timestamp())):
                raise DomainError("INVALID_SESSION_TIME", 422)
            org = await tx.get(Organization, organization_id)
            inserted = await tx.scalar(
                insert(EventSession)
                .values(
                    **values,
                    organization_id=organization_id,
                    status="DRAFT",
                    is_demo=org.is_demo,
                    demo_run_id=org.demo_run_id,
                )
                .on_conflict_do_nothing(index_elements=[EventSession.id])
                .returning(EventSession.id)
            )
            if inserted:
                tx.add(
                    AuditLog(
                        event_type="session_created",
                        aggregate_id=inserted,
                        actor_id=actor.user_id,
                        correlation_id=correlation_id(),
                        details={},
                    )
                )
                response.status_code = 201
            existing = await tx.get(EventSession, payload.id)
        if existing.organization_id != organization_id or any(
            getattr(existing, k) != v for k, v in values.items()
        ):
            raise DomainError("IDEMPOTENCY_CONFLICT", 409)
        return {"id": existing.id, "status": existing.status}


@router.post("/sessions/{session_id}/publish")
async def publish(session_id: UUID, request: Request, response: Response, actor: Identity):
    response.headers["Cache-Control"] = "no-store"
    async with request.app.state.database.transaction() as tx:
        event, _ = await lock_session(tx, session_id)
        await require_coordinator(tx, actor, event.organization_id)
        if event.status in {"OPEN", "FULL"}:
            return {"id": event.id, "status": event.status}
        if event.status != "DRAFT":
            raise DomainError("SESSION_CLOSED", 409)
        if event.starts_at <= await tx.scalar(select(func.clock_timestamp())):
            raise DomainError("INVALID_SESSION_TIME", 422)
        event.status = "OPEN"
        tx.add(
            AuditLog(
                event_type="session_published",
                aggregate_id=event.id,
                actor_id=actor.user_id,
                correlation_id=correlation_id(),
                details={},
            )
        )
        return {"id": event.id, "status": event.status}
