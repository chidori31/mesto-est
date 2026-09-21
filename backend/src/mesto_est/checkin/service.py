import re
from uuid import uuid4

from sqlalchemy import func, select

from mesto_est.auth.permissions import require_coordinator
from mesto_est.checkin.issuance import issue_pass
from mesto_est.logging import correlation_id
from mesto_est.models import AuditLog, Booking, CheckIn, EventSession, Pass
from mesto_est.participation.contracts import DomainError
from mesto_est.participation.locking import lock_session
from mesto_est.participation.transactions import retry_transaction


def admissible(booking, event, now, credential=None):
    return (
        booking.status == "CONFIRMED"
        and event.status in {"OPEN", "FULL"}
        and now < event.ends_at
        and (credential is None or credential.revoked_at is None)
    )


def normalize_credential(token, short_code):
    if (token is None) == (short_code is None):
        raise DomainError("INVALID_PASS_INPUT", 422)
    if token is not None:
        if not isinstance(token, str) or not re.fullmatch("[0-9a-f]{32}", token):
            raise DomainError("INVALID_PASS_INPUT", 422)
        return Pass.token == token
    if not isinstance(short_code, str) or not re.fullmatch(
        r"[0-9A-HJKMNP-TV-Za-hjkmnp-tv-z]{5}-?[0-9A-HJKMNP-TV-Za-hjkmnp-tv-z]{5}", short_code
    ):
        raise DomainError("INVALID_PASS_INPUT", 422)
    return Pass.short_code == short_code.replace("-", "").upper()


class CheckInService:
    def __init__(self, database):
        self.database = database

    async def _lock(self, tx, session_id):
        return await lock_session(tx, session_id)

    @retry_transaction
    async def issue_for_owner(self, actor, booking_id):
        async with self.database.transaction() as tx:
            session_id = await tx.scalar(
                select(Booking.session_id).where(
                    Booking.id == booking_id, Booking.user_id == actor.user_id
                )
            )
            if session_id is None:
                raise DomainError("NOT_FOUND", 404)
            event, now = await self._lock(tx, session_id)
            booking = await tx.get(Booking, booking_id, populate_existing=True)
            existing = await tx.scalar(select(Pass).where(Pass.booking_id == booking_id))
            if existing is not None:
                return {"booking_id": str(booking_id)}  # Never resurrect or rotate a pass.
            now = await tx.scalar(select(func.clock_timestamp()))
            if not admissible(booking, event, now):
                raise DomainError("PASS_INVALID")
            await issue_pass(tx, booking_id)
            tx.add(
                AuditLog(
                    event_type="pass_issued",
                    aggregate_id=booking_id,
                    actor_id=actor.user_id,
                    correlation_id=correlation_id(),
                    occurred_at=now,
                )
            )
            return {"booking_id": str(booking_id)}

    @retry_transaction
    async def check_in(self, actor, session_id, *, token=None, short_code=None):
        predicate = normalize_credential(token, short_code)
        async with self.database.transaction() as tx:
            event, now = await self._lock(tx, session_id)
            await require_coordinator(tx, actor, event.organization_id)
            # Permission precedes credential lookup; never reveal another tenant's pass.
            row = (
                await tx.execute(
                    select(Pass, Booking, EventSession.organization_id)
                    .join(Booking, Pass.booking_id == Booking.id)
                    .join(EventSession, Booking.session_id == EventSession.id)
                    .where(predicate)
                )
            ).first()
            if row is None or row[2] != event.organization_id:
                raise DomainError("PASS_NOT_FOUND", 404)
            credential, booking, _ = row
            if booking.session_id != session_id:
                raise DomainError("PASS_WRONG_SESSION")
            existing = await tx.scalar(select(CheckIn).where(CheckIn.pass_id == credential.id))
            if existing is not None:
                return self.result(existing, booking, event, repeated=True)
            now = await tx.scalar(select(func.clock_timestamp()))
            if not admissible(booking, event, now, credential):
                raise DomainError("PASS_INVALID")
            checked = CheckIn(
                id=uuid4(), pass_id=credential.id, checked_at=now, checked_by=actor.user_id
            )
            tx.add(checked)
            tx.add(
                AuditLog(
                    event_type="checked_in",
                    aggregate_id=credential.id,
                    actor_id=actor.user_id,
                    correlation_id=correlation_id(),
                    occurred_at=now,
                    details={"session_id": str(session_id), "booking_id": str(booking.id)},
                )
            )
            await tx.flush()
            return self.result(checked, booking, event, repeated=False)

    @staticmethod
    def result(checked, booking, event, *, repeated):
        return {
            "status": "ALREADY_CHECKED_IN" if repeated else "CHECKED_IN",
            "message": "Пропуск уже использован" if repeated else "Посещение отмечено",
            "check_in": {"id": str(checked.id), "checked_at": checked.checked_at},
            "booking_id": str(booking.id),
            "session_id": str(event.id),
            "booking_status": booking.status,
            "session_status": event.status,
        }
