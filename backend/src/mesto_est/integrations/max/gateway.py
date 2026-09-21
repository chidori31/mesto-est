from sqlalchemy import func, update
from sqlalchemy.dialects.postgresql import insert

from mesto_est.auth.actor import Actor
from mesto_est.models import MaxUser
from mesto_est.participation.service import ParticipationService
from mesto_est.participation.views import ParticipationReader


class DatabaseParticipationGateway:
    def __init__(self, database, *, offer_ttl_seconds=1200):
        self.database = database
        self.service = ParticipationService(database, offer_ttl_seconds)
        self.reader = ParticipationReader(database)

    async def actor(self, max_user_id, *, started=False):
        fields = {"delivery_state": "REACHABLE", "updated_at": func.clock_timestamp()}
        if started:
            fields["bot_started_at"] = func.clock_timestamp()
        async with self.database.transaction() as tx:
            user_id = await tx.scalar(
                insert(MaxUser)
                .values(max_user_id=max_user_id, **fields)
                .on_conflict_do_update(index_elements=[MaxUser.max_user_id], set_=fields)
                .returning(MaxUser.id)
            )
        return Actor(user_id)

    async def stop(self, max_user_id):
        async with self.database.transaction() as tx:
            await tx.execute(
                update(MaxUser)
                .where(MaxUser.max_user_id == max_user_id)
                .values(delivery_state="UNREACHABLE", updated_at=func.clock_timestamp())
            )

    async def execute(self, command):
        return await self.service.execute(command)

    async def session(self, actor, session_id):
        return await self.reader.session(actor, session_id)

    async def resource(self, actor, kind, resource_id):
        return await self.reader.resource(actor, kind, resource_id)

    async def mine(self, actor):
        return await self.reader.mine(actor)
