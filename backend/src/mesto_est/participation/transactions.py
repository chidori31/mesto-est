import asyncio
import random
from collections.abc import Awaitable, Callable
from functools import wraps

from sqlalchemy.exc import DBAPIError


def retry_transaction[**P, T](operation: Callable[P, Awaitable[T]]) -> Callable[P, Awaitable[T]]:
    """Retry only known aborts, after the entire transaction context has rolled back.

    The decorated operation must open a fresh transaction on every invocation and
    perform no external side effects. Connection failures/unknown commit outcomes
    are left to the caller, which can replay its immutable command safely.
    """

    @wraps(operation)
    async def run(*args: P.args, **kwargs: P.kwargs) -> T:
        for attempt in range(3):
            try:
                return await operation(*args, **kwargs)
            except DBAPIError as exc:
                state = getattr(exc.orig, "sqlstate", None)
                # SQLAlchemy's asyncpg adapter preserves the structured PG error as cause.
                constraint = getattr(exc.orig.__cause__, "constraint_name", None)
                receipt_collision = state == "23505" and constraint == "uq_receipt_actor_command"
                if attempt == 2 or not (state in {"40P01", "40001"} or receipt_collision):
                    raise
                # No locks/connections from the failed attempt remain held during backoff.
                await asyncio.sleep(random.uniform(0.01, 0.05) * (attempt + 1))
        raise AssertionError("Unreachable retry state")

    return run
