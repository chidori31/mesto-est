"""Owner-scoped reads and explicit idempotent repair of missing legacy passes."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import func, select

from mesto_est.auth.actor import Actor
from mesto_est.auth.dependencies import get_actor
from mesto_est.checkin.service import CheckInService, admissible
from mesto_est.models import Booking, CheckIn, EventSession, Pass, Venue
from mesto_est.participation.contracts import DomainError

router = APIRouter(prefix="/api/me", tags=["miniapp"])
Identity = Annotated[Actor, Depends(get_actor)]


def booking_query(actor):
    return (
        select(Booking, EventSession, Venue, func.clock_timestamp())
        .join(EventSession, Booking.session_id == EventSession.id)
        .join(Venue, EventSession.venue_id == Venue.id)
        .where(Booking.user_id == actor.user_id)
    )


def present(row):
    booking, session, venue, now = row
    status = "CONFIRMED"
    if booking.status == "CANCELLED" or session.status == "CANCELLED":
        status = "CANCELLED"
    elif session.ends_at <= now or session.status == "COMPLETED":
        status = "EXPIRED"
    return dict(
        id=str(booking.id),
        title=session.title,
        status=status,
        starts_at=session.starts_at,
        ends_at=session.ends_at,
        timezone=venue.timezone,
        venue=venue.name,
        address=venue.address,
        instructions=session.instructions,
        is_demo=session.is_demo,
    )


@router.get("/bookings")
async def bookings(
    request: Request,
    response: Response,
    actor: Identity,
    offset: Annotated[int, Query(ge=0, le=100000)] = 0,
):
    response.headers["Cache-Control"] = "no-store"
    async with request.app.state.database.transaction() as tx:
        rows = (
            await tx.execute(
                booking_query(actor)
                .order_by(EventSession.starts_at.desc(), Booking.id)
                .offset(offset)
                .limit(21)
            )
        ).all()
    username = request.app.state.settings.max_bot_username
    return dict(
        items=[present(row) for row in rows[:20]],
        has_more=len(rows) > 20,
        auth_mode=request.state.auth_mode,
        start_param=request.state.start_param,
        bot_url=f"https://max.ru/{username}" if username else None,
    )


@router.get("/bookings/{booking_id}")
async def detail(booking_id: UUID, request: Request, response: Response, actor: Identity):
    response.headers["Cache-Control"] = "no-store"
    async with request.app.state.database.transaction() as tx:
        row = (await tx.execute(booking_query(actor).where(Booking.id == booking_id))).first()
        if row is None:
            raise DomainError("NOT_FOUND", 404)
        return present(row)


@router.get("/bookings/{booking_id}/pass")
async def pass_view(booking_id: UUID, request: Request, response: Response, actor: Identity):
    response.headers["Cache-Control"] = "no-store"
    async with request.app.state.database.transaction() as tx:
        # One statement snapshot prevents mixing cancellation and pass reads.
        row = (
            await tx.execute(
                booking_query(actor)
                .add_columns(Pass, CheckIn)
                .outerjoin(Pass, Pass.booking_id == Booking.id)
                .outerjoin(CheckIn, CheckIn.pass_id == Pass.id)
                .where(Booking.id == booking_id)
            )
        ).first()
        if row is None:
            raise DomainError("NOT_FOUND", 404)
        booking = present(row[:4])
        credential, checkin = row[4:]
        status = "NOT_ISSUED" if credential is None else "VALID"
        if not admissible(row[0], row[1], row[3]):
            status = "CLOSED"
        if credential is not None and credential.revoked_at is not None:
            status = "REVOKED"
        if checkin is not None:
            status = "USED"
        return dict(
            booking_id=str(booking_id),
            status=status,
            booking=booking,
            token=credential.token if status == "VALID" else None,
            short_code=credential.short_code if status == "VALID" else None,
            check_in={"checked_at": checkin.checked_at} if checkin else None,
        )


@router.post("/bookings/{booking_id}/pass")
async def issue_pass(booking_id: UUID, request: Request, response: Response, actor: Identity):
    response.headers["Cache-Control"] = "no-store"
    return await CheckInService(request.app.state.database).issue_for_owner(actor, booking_id)
