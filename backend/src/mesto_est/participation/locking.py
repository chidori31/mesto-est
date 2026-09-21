from sqlalchemy import func, select, text

from mesto_est.models import EventSession
from mesto_est.participation.contracts import DomainError


async def lock_session(tx, session_id):
    await tx.execute(text("SET LOCAL lock_timeout = '2s'"))
    event = await tx.scalar(
        select(EventSession)
        .where(EventSession.id == session_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if event is None:
        raise DomainError("NOT_FOUND", 404)
    now = await tx.scalar(select(func.clock_timestamp()))
    return event, now
