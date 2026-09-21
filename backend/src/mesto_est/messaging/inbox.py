from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from mesto_est.messaging.models import WebhookInbox


class InboxStore:
    def __init__(self, database):
        self.database = database

    async def save(self, digest, event):
        async with self.database.transaction() as tx:
            inserted = await tx.scalar(
                insert(WebhookInbox)
                .values(delivery_hash=digest, normalized_event=event.model_dump(mode="json"))
                .on_conflict_do_nothing(constraint="uq_inbox_delivery_hash")
                .returning(WebhookInbox.id)
            )
            if inserted is not None:
                return inserted
            return await tx.scalar(
                select(WebhookInbox.id).where(WebhookInbox.delivery_hash == digest)
            )
