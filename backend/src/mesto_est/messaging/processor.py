from contextlib import asynccontextmanager
from dataclasses import asdict, replace

from sqlalchemy import select

from mesto_est.audit import ResourceType
from mesto_est.integrations.max.bot import BotHandler
from mesto_est.integrations.max.gateway import DatabaseParticipationGateway
from mesto_est.integrations.max.schemas import BotEvent
from mesto_est.messaging.queue import QueueStore
from mesto_est.models import MaxUser, NotificationOutbox, WebhookInbox
from mesto_est.participation.transactions import retry_transaction


class LostLease(Exception):
    pass


class BoundDatabase:
    """Read helpers share the inbox transaction; no hidden commits or global context."""

    def __init__(self, tx):
        self.tx = tx

    @asynccontextmanager
    async def transaction(self):
        yield self.tx

    session = transaction


class InboxGateway(DatabaseParticipationGateway):
    def __init__(self, tx, ttl, correlation_id):
        super().__init__(BoundDatabase(tx), offer_ttl_seconds=ttl)
        self.tx, self.reference = tx, None
        self.correlation_id = correlation_id

    async def execute(self, command):
        # DomainError must undo any partial changes before the handler constructs an error reply.
        async with self.tx.begin_nested():
            return await self.service.execute_in(
                self.tx, replace(command, correlation_id=self.correlation_id)
            )

    async def resource(self, actor, kind, resource_id):
        result = await super().resource(actor, kind, resource_id)
        self.reference = {"kind": "resource", "type": kind.value, "id": str(resource_id)}
        return result

    async def session(self, actor, session_id):
        result = await super().session(actor, session_id)
        self.reference = {
            "kind": "resource",
            "type": ResourceType.SESSION.value,
            "id": str(session_id),
        }
        return result

    async def mine(self, actor):
        result = await super().mine(actor)
        self.reference = {"kind": "mine"}
        return result


class InboxProcessor:
    def __init__(self, database, queue: QueueStore, ttl):
        self.database, self.queue, self.ttl = database, queue, ttl

    @retry_transaction
    async def process(self, claim):
        async with self.database.transaction() as tx:
            inbox = await tx.scalar(
                select(WebhookInbox).where(*self.queue.owned(WebhookInbox, claim))
            )
            if inbox is None:
                raise LostLease
            event = BotEvent.model_validate(inbox.normalized_event)
            gateway = InboxGateway(tx, self.ttl, inbox.id)
            card = await BotHandler(gateway, None).prepare(event)
            if card is not None:
                recipient = await tx.scalar(
                    select(MaxUser.id).where(MaxUser.max_user_id == event.user_id)
                )
                tx.add(
                    NotificationOutbox(
                        kind="bot_reply",
                        aggregate_id=inbox.id,
                        recipient_user_id=recipient,
                        dedupe_key=f"bot_reply:{inbox.id}",
                        payload={
                            "correlation_id": str(inbox.id),
                            "card": asdict(card),
                            "refresh": gateway.reference,
                            "callback_id": event.callback_id,
                            "can_edit": event.can_edit,
                        },
                    )
                )
            if not await self.queue.finish(WebhookInbox, claim, "DONE", tx=tx):
                raise LostLease  # rolls back domain, audit, receipt and reply together
