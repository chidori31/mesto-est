from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID, uuid4

from sqlalchemy import and_, func, or_, select, update

from mesto_est.messaging.retry import backoff
from mesto_est.models import NotificationOutbox


@dataclass(frozen=True)
class Claim:
    id: UUID
    token: UUID
    attempts: int


@dataclass(frozen=True)
class Exhausted:
    id: UUID


class QueueStore:
    def __init__(self, database, *, max_attempts=8, lease_seconds=60):
        self.database = database
        self.max_attempts = max_attempts
        self.lease_seconds = lease_seconds

    async def claim(self, model, *, record_id=None):
        async with self.database.transaction() as tx:
            now = await tx.scalar(select(func.clock_timestamp()))
            due = or_(
                and_(model.status == "PENDING", model.next_attempt_at <= now),
                and_(model.status == "PROCESSING", model.lease_until <= now),
            )
            query = select(model).where(due).order_by(model.next_attempt_at, model.id).limit(1)
            if record_id is not None:
                query = query.where(model.id == record_id)
            row = await tx.scalar(query.with_for_update(skip_locked=True))
            if row is None:
                return None
            row.updated_at = now
            if row.attempts >= self.max_attempts:
                row.status, row.claim_token, row.lease_until = "FAILED", None, None
                row.last_error_code = "ATTEMPTS_EXHAUSTED"
                return Exhausted(row.id)
            row.status = "PROCESSING"
            row.attempts += 1
            row.claim_token = uuid4()
            row.lease_until = now + timedelta(seconds=self.lease_seconds)
            return Claim(row.id, row.claim_token, row.attempts)

    @staticmethod
    def owned(model, claim):
        return (
            model.id == claim.id,
            model.status == "PROCESSING",
            model.claim_token == claim.token,
            model.lease_until > func.clock_timestamp(),
        )

    async def finish(self, model, claim, status, *, error=None, mid=None, delay=0, tx=None):
        values = dict(
            status=status,
            claim_token=None,
            lease_until=None,
            last_error_code=error,
            updated_at=func.clock_timestamp(),
            next_attempt_at=func.clock_timestamp() + timedelta(seconds=delay),
        )
        if model is NotificationOutbox:
            values["external_message_id"] = mid
        query = update(model).where(*self.owned(model, claim)).values(**values).returning(model.id)
        if tx is not None:
            return await tx.scalar(query) is not None
        async with self.database.transaction() as session:
            return await session.scalar(query) is not None

    async def fail(self, model, claim, code, *, retryable):
        retry = retryable and claim.attempts < self.max_attempts
        return await self.finish(
            model,
            claim,
            "PENDING" if retry else "FAILED",
            error=code,
            delay=backoff(claim.attempts) if retry else 0,
        )
