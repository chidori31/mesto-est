"""Legacy M5 test harness only. Production and CLI use messaging.worker since M6.

Do not instantiate this unfenced harness alongside a worker. Kept for M5 regression tests.
"""

from sqlalchemy import update

from mesto_est.audit import ResourceType
from mesto_est.auth.actor import Actor
from mesto_est.integrations.max.bot import BackendUnavailable
from mesto_est.integrations.max.client import MaxApiError
from mesto_est.integrations.max.presentation import render
from mesto_est.integrations.max.schemas import BotEvent
from mesto_est.logging import log_event
from mesto_est.models import MaxUser, NotificationOutbox, WebhookInbox

NOTIFICATION_RESOURCES = {
    "offer_created": ResourceType.OFFER,
    "offer_declined": ResourceType.OFFER,
    "offer_expired": ResourceType.OFFER,
    "offer_cancelled": ResourceType.OFFER,
    "booking_confirmed": ResourceType.BOOKING,
    "booking_cancelled": ResourceType.BOOKING,
    "waitlist_left": ResourceType.WAITLIST_ENTRY,
}


class OneShotAdapter:
    def __init__(self, database, handler, transport):
        self.database, self.handler, self.transport = database, handler, transport

    async def _finish(self, model, record_id, status, *, error=None, mid=None):
        fields = {"status": status, "attempts": model.attempts + 1, "last_error_code": error}
        if model is NotificationOutbox:
            fields["external_message_id"] = mid
        async with self.database.transaction() as tx:
            await tx.execute(
                update(model)
                .where(model.id == record_id, model.status == "PENDING")
                .values(**fields)
            )

    async def process_once(self, inbox_id):
        async with self.database.session() as tx:
            record = await tx.get(WebhookInbox, inbox_id)
            if record is None:
                raise ValueError("INBOX_NOT_FOUND")
            if record.status != "PENDING":
                return
            event = BotEvent.model_validate(record.normalized_event)
        try:
            await self.handler.handle(event)
        except (MaxApiError, BackendUnavailable) as exc:
            code = exc.code if isinstance(exc, MaxApiError) else "BACKEND_UNAVAILABLE"
            await self._finish(WebhookInbox, inbox_id, "PENDING", error=code)
            log_event("max_delivery_failed")
            raise
        await self._finish(WebhookInbox, inbox_id, "DONE")

    async def deliver_once(self, outbox_id):
        async with self.database.session() as tx:
            record = await tx.get(NotificationOutbox, outbox_id)
            if record is None:
                raise ValueError("OUTBOX_NOT_FOUND")
            if record.status != "PENDING":
                return
            recipient = await tx.get(MaxUser, record.recipient_user_id)
            kind = NOTIFICATION_RESOURCES.get(record.kind)
            if kind is None:
                raise ValueError("UNSUPPORTED_NOTIFICATION")
        view = await self.handler.gateway.resource(Actor(recipient.id), kind, record.aggregate_id)
        # Delivery state is a last-observed hint: MAX may deliver lifecycle events out of order.
        # Only stale domain facts justify discarding a notification without contacting MAX.
        if record.kind == "offer_created" and view.state != "OFFERED":
            await self._finish(NotificationOutbox, outbox_id, "SUPPRESSED")
            return
        try:
            mid = await self.transport.send(recipient.max_user_id, render(view))
        except MaxApiError as exc:
            await self._finish(NotificationOutbox, outbox_id, "PENDING", error=exc.code)
            log_event("max_delivery_failed")
            raise
        await self._finish(NotificationOutbox, outbox_id, "SENT", mid=mid)
