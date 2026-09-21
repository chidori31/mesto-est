import json
import logging
import sys
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime
from uuid import UUID, uuid4

request_id: ContextVar[str] = ContextVar("request_id", default="-")
log_context: ContextVar[dict | None] = ContextVar("log_context", default=None)
logger = logging.getLogger("mesto_est")
ID_FIELDS = frozenset(
    {
        "actor_id",
        "recipient_id",
        "session_id",
        "booking_id",
        "offer_id",
        "entry_id",
        "organization_id",
        "inbox_id",
        "outbox_id",
        "resource_id",
        "correlation_id",
        "command_id",
    }
)
ACTIONS = frozenset(
    {
        "book_session",
        "join_waitlist",
        "leave_waitlist",
        "cancel_booking",
        "accept_offer",
        "decline_offer",
        "cancel_session",
        "check_in",
        "context",
        "create_session",
        "publish",
        "organizations",
        "venues",
        "sessions",
        "detail",
        "participants",
        "mine",
        "booking",
        "pass_view",
        "issue_pass",
        "webhook",
        "send",
        "answer",
        "expire",
    }
)
OUTCOMES = frozenset(
    {
        "COMMITTED",
        "SENT",
        "SUPPRESSED",
        "DONE",
        "PENDING",
        "FAILED",
        "LOST_LEASE",
        "CLAIMED",
        "EXHAUSTED",
        "SUCCESS",
        "RETRYABLE",
        "PERMANENT",
    }
)


def bind_log_context(**fields) -> None:
    # Formatter still enforces types/allowlists. No caller-controlled text is emitted.
    log_context.set({**(log_context.get() or {}), **fields})


@contextmanager
def logging_scope(**fields):
    token = log_context.set({**(log_context.get() or {}), **fields})
    try:
        yield
    finally:
        log_context.reset(token)


def correlation_id() -> UUID:
    try:
        return UUID(request_id.get())
    except ValueError:
        return uuid4()


EVENTS = frozenset(
    {
        "request_completed",
        "request_failed",
        "database_not_ready",
        "schema_not_ready",
        "application_started",
        "application_stopped",
        "configuration_invalid",
        "startup_failed",
        "max_update_ignored",
        "max_inbox_unavailable",
        "max_delivery_failed",
        "max_backend_failed",
        "worker_started",
        "worker_stopped",
        "worker_tick",
        "worker_failed",
        "worker_expiration_failed",
        "worker_claim",
        "worker_result",
        "max_request_result",
        "max_update_accepted",
    }
)


class JsonFormatter(logging.Formatter):
    """Allowlist fields. Never interpolate arbitrary messages or exception objects."""

    def format(self, record: logging.LogRecord) -> str:
        candidate = getattr(record, "event", None)
        event = candidate if record.name == "mesto_est" and candidate in EVENTS else "library_log"
        payload = {
            "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "request_id": request_id.get(),
            "event": event,
        }
        if event == "configuration_invalid":
            payload["message"] = "Check environment settings; DATABASE_URL is required."
        status = getattr(record, "status_code", None)
        if isinstance(status, int):
            payload["status_code"] = status
        if event != "library_log":
            for key in ID_FIELDS:
                value = getattr(record, key, None)
                if isinstance(value, UUID):
                    payload[key] = str(value)
            for key, allowed in (("action", ACTIONS), ("outcome", OUTCOMES)):
                value = getattr(record, key, None)
                if isinstance(value, str) and value in allowed:
                    payload[key] = value
            attempts = getattr(record, "attempts", None)
            if type(attempts) is int and 0 <= attempts <= 32:
                payload["attempts"] = attempts
        return json.dumps(payload, ensure_ascii=True)


def configure_logging(level: str) -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level)
    # Avoid SQL/HTTP libraries printing connection details through their own handlers.
    for name in ("mesto_est", "uvicorn", "uvicorn.error", "uvicorn.access", "sqlalchemy", "httpx"):
        foreign = logging.getLogger(name)
        foreign.handlers.clear()
        foreign.propagate = True
        foreign.setLevel(level)
    # SQLAlchemy INFO enables SQL statement logging even when echo=False.
    logging.getLogger("sqlalchemy").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)


def log_event(
    event: str, *, level: int = logging.INFO, status_code: int | None = None, **fields
) -> None:
    if event not in EVENTS:
        raise ValueError("Unknown logging event")
    extra = {**(log_context.get() or {}), **fields, "event": event, "status_code": status_code}
    logger.log(level, "", extra=extra)
