from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request, Response
from pydantic import BaseModel

from mesto_est.auth.actor import Actor
from mesto_est.auth.dependencies import get_actor
from mesto_est.logging import bind_log_context, request_id
from mesto_est.participation.contracts import Action, Command, DomainError
from mesto_est.participation.service import ParticipationService

router = APIRouter(prefix="/api", tags=["participation"])
AuthenticatedActor = Annotated[Actor, Depends(get_actor)]
CommandId = Annotated[UUID, Header(alias="Idempotency-Key")]


class ParticipationResponse(BaseModel):
    resource_type: str
    resource_id: UUID
    status: str


async def execute(
    request: Request,
    response: Response,
    action: Action,
    actor: Actor,
    target_id: UUID,
    command_id: UUID,
    *,
    report_creation: bool = False,
) -> ParticipationResponse:
    service = ParticipationService(
        request.app.state.database,
        offer_ttl_seconds=request.app.state.settings.offer_ttl_seconds,
    )
    result = await service.execute(
        Command(
            action=action,
            actor=actor,
            target_id=target_id,
            command_id=command_id,
            correlation_id=UUID(request_id.get()),
        )
    )
    bind_log_context(
        actor_id=actor.user_id,
        command_id=command_id,
        resource_id=result.resource_id,
        **{result.resource_type.value.lower() + "_id": result.resource_id},
    )
    # A conflict may have committed expiration/reallocation. Only translate it
    # to an HTTP error after the application transaction has returned.
    if result.code:
        raise DomainError(result.code, 409)
    response.status_code = 201 if report_creation and result.created else 200
    return ParticipationResponse(
        resource_type=result.resource_type,
        resource_id=result.resource_id,
        status=result.status,
    )


@router.post("/sessions/{session_id}/bookings", responses={201: {"model": ParticipationResponse}})
async def book_session(
    session_id: UUID,
    request: Request,
    response: Response,
    actor: AuthenticatedActor,
    command_id: CommandId,
) -> ParticipationResponse:
    return await execute(
        request, response, Action.BOOK_SESSION, actor, session_id, command_id, report_creation=True
    )


@router.post("/sessions/{session_id}/waitlist", responses={201: {"model": ParticipationResponse}})
async def join_waitlist(
    session_id: UUID,
    request: Request,
    response: Response,
    actor: AuthenticatedActor,
    command_id: CommandId,
) -> ParticipationResponse:
    return await execute(
        request, response, Action.JOIN_WAITLIST, actor, session_id, command_id, report_creation=True
    )


@router.delete("/waitlist/{entry_id}")
async def leave_waitlist(
    entry_id: UUID,
    request: Request,
    response: Response,
    actor: AuthenticatedActor,
    command_id: CommandId,
) -> ParticipationResponse:
    return await execute(request, response, Action.LEAVE_WAITLIST, actor, entry_id, command_id)


@router.post("/bookings/{booking_id}/cancel")
async def cancel_booking(
    booking_id: UUID,
    request: Request,
    response: Response,
    actor: AuthenticatedActor,
    command_id: CommandId,
) -> ParticipationResponse:
    return await execute(request, response, Action.CANCEL_BOOKING, actor, booking_id, command_id)


@router.post("/offers/{offer_id}/accept")
async def accept_offer(
    offer_id: UUID,
    request: Request,
    response: Response,
    actor: AuthenticatedActor,
    command_id: CommandId,
) -> ParticipationResponse:
    return await execute(request, response, Action.ACCEPT_OFFER, actor, offer_id, command_id)


@router.post("/offers/{offer_id}/decline")
async def decline_offer(
    offer_id: UUID,
    request: Request,
    response: Response,
    actor: AuthenticatedActor,
    command_id: CommandId,
) -> ParticipationResponse:
    return await execute(request, response, Action.DECLINE_OFFER, actor, offer_id, command_id)


@router.post("/admin/sessions/{session_id}/cancel")
async def cancel_session(
    session_id: UUID,
    request: Request,
    response: Response,
    actor: AuthenticatedActor,
    command_id: CommandId,
) -> ParticipationResponse:
    return await execute(request, response, Action.CANCEL_SESSION, actor, session_id, command_id)
