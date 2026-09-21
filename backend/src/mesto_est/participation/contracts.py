from dataclasses import dataclass, field
from enum import StrEnum
from uuid import UUID, uuid4

from mesto_est.audit import ResourceType
from mesto_est.auth.actor import Actor


class Action(StrEnum):
    BOOK_SESSION = "book_session"
    JOIN_WAITLIST = "join_waitlist"
    LEAVE_WAITLIST = "leave_waitlist"
    CANCEL_BOOKING = "cancel_booking"
    ACCEPT_OFFER = "accept_offer"
    DECLINE_OFFER = "decline_offer"
    CANCEL_SESSION = "cancel_session"


@dataclass(frozen=True)
class Command:
    action: Action
    actor: Actor
    target_id: UUID
    command_id: UUID
    correlation_id: UUID = field(default_factory=uuid4)


@dataclass(frozen=True)
class Result:
    resource_type: ResourceType
    resource_id: UUID
    status: str
    created: bool = False
    code: str | None = None


class DomainError(Exception):
    def __init__(self, code: str, http_status: int = 409):
        self.code = code
        self.http_status = http_status
        super().__init__(code)
