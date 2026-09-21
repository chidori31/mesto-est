from collections import deque
from time import monotonic
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from mesto_est.auth.actor import Actor
from mesto_est.auth.dependencies import get_actor
from mesto_est.auth.permissions import require_coordinator
from mesto_est.checkin.service import CheckInService
from mesto_est.logging import bind_log_context
from mesto_est.models import EventSession, Venue
from mesto_est.participation.contracts import DomainError

router = APIRouter(prefix="/api/check-in", tags=["check-in"])
Identity = Annotated[Actor, Depends(get_actor)]


class AttemptLimiter:
    """M0 single API process guard. Shared enforcement required before API scale-out."""

    def __init__(self):
        self.attempts = {}

    def take(self, actor):
        now = monotonic()
        for key in list(self.attempts):
            queue = self.attempts[key]
            while queue and queue[0] <= now - 60:
                queue.popleft()
            if not queue:
                del self.attempts[key]
        if actor not in self.attempts and len(self.attempts) >= 10000:
            raise DomainError("CHECKIN_RATE_LIMIT", 429)
        queue = self.attempts.setdefault(actor, deque())
        if len(queue) >= 30:
            raise DomainError("CHECKIN_RATE_LIMIT", 429)
        queue.append(now)


class AdmissionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str | None = Field(default=None, max_length=32)
    short_code: str | None = Field(default=None, max_length=11)


@router.get("/sessions/{session_id}")
async def context(session_id: UUID, request: Request, response: Response, actor: Identity):
    response.headers["Cache-Control"] = "no-store"
    async with request.app.state.database.transaction() as tx:
        event = await tx.get(EventSession, session_id)
        if event is None:
            raise DomainError("NOT_FOUND", 404)
        await require_coordinator(tx, actor, event.organization_id)
        venue = await tx.get(Venue, event.venue_id)
        return dict(
            id=str(event.id),
            title=event.title,
            starts_at=event.starts_at,
            ends_at=event.ends_at,
            timezone=venue.timezone,
            venue=venue.name,
            is_demo=event.is_demo,
            status=event.status,
        )


@router.post("/sessions/{session_id}")
async def check_in(
    session_id: UUID, payload: AdmissionInput, request: Request, response: Response, actor: Identity
):
    response.headers["Cache-Control"] = "no-store"
    request.app.state.checkin_limiter.take(actor.user_id)
    result = await CheckInService(request.app.state.database).check_in(
        actor, session_id, token=payload.token, short_code=payload.short_code
    )
    bind_log_context(actor_id=actor.user_id, booking_id=UUID(result["booking_id"]))
    response.status_code = 201 if result["status"] == "CHECKED_IN" else 200
    return result
