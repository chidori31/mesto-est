from enum import StrEnum


class BookingStatus(StrEnum):
    CONFIRMED = "CONFIRMED"
    CANCELLED = "CANCELLED"


class WaitlistStatus(StrEnum):
    WAITING = "WAITING"
    OFFERED = "OFFERED"
    FULFILLED = "FULFILLED"
    LEFT = "LEFT"


class OfferStatus(StrEnum):
    ACTIVE = "ACTIVE"
    ACCEPTED = "ACCEPTED"
    DECLINED = "DECLINED"
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"


class SessionStatus(StrEnum):
    DRAFT = "DRAFT"
    OPEN = "OPEN"
    FULL = "FULL"
    CANCELLED = "CANCELLED"
    COMPLETED = "COMPLETED"


_EDGES = {
    BookingStatus: frozenset({("CONFIRMED", "CANCELLED")}),
    WaitlistStatus: frozenset(
        {("WAITING", "OFFERED"), ("WAITING", "LEFT"), ("OFFERED", "FULFILLED"), ("OFFERED", "LEFT")}
    ),
    OfferStatus: frozenset(
        {
            ("ACTIVE", "ACCEPTED"),
            ("ACTIVE", "DECLINED"),
            ("ACTIVE", "EXPIRED"),
            ("ACTIVE", "CANCELLED"),
        }
    ),
    SessionStatus: frozenset(
        {
            ("DRAFT", "OPEN"),
            ("DRAFT", "CANCELLED"),
            ("OPEN", "FULL"),
            ("FULL", "OPEN"),
            ("OPEN", "CANCELLED"),
            ("FULL", "CANCELLED"),
            ("OPEN", "COMPLETED"),
            ("FULL", "COMPLETED"),
        }
    ),
}


class InvalidTransition(ValueError):
    pass


def transition[S: StrEnum](source: S, target: S) -> S:
    """Validate only the graph edge. Authorization/time/capacity guards belong to M3.

    Self-edges are not transitions. Command no-ops/idempotency are a service concern.
    Exact types matter: different StrEnums can have identical string values.
    """
    if type(source) is not type(target) or (source, target) not in _EDGES.get(type(source), ()):
        raise InvalidTransition("Transition is not allowed")
    return target
