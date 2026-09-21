import asyncio
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from mesto_est.messaging.models import MaxDeliveryBudget


class DatabaseRateLimiter:
    def __init__(self, database):
        self.database = database

    async def try_acquire(self):
        async with self.database.transaction() as tx:
            await tx.execute(
                insert(MaxDeliveryBudget)
                .values(id=1, next_send_at=func.clock_timestamp())
                .on_conflict_do_nothing(index_elements=[MaxDeliveryBudget.id])
            )
            gate = await tx.scalar(
                select(MaxDeliveryBudget).where(MaxDeliveryBudget.id == 1).with_for_update()
            )
            now = await tx.scalar(select(func.clock_timestamp()))
            if gate.next_send_at > now:
                return False
            gate.next_send_at = now + timedelta(seconds=0.55)
            return True

    async def acquire(self):
        # The signal lives in PostgreSQL across processes; a local Event cannot observe it.
        while not await self.try_acquire():  # noqa: ASYNC110
            await asyncio.sleep(0.1)
