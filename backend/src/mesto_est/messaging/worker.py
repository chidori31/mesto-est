import asyncio
from uuid import UUID, uuid4, uuid5

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

from mesto_est.audit import ResourceType
from mesto_est.auth.actor import Actor
from mesto_est.integrations.max.callbacks import decode
from mesto_est.integrations.max.client import MaxApiError
from mesto_est.integrations.max.gateway import DatabaseParticipationGateway
from mesto_est.integrations.max.once import NOTIFICATION_RESOURCES
from mesto_est.integrations.max.presentation import Button, Card, render, render_list
from mesto_est.logging import bind_log_context, log_event, logging_scope
from mesto_est.messaging.processor import InboxProcessor, LostLease
from mesto_est.messaging.queue import Exhausted, QueueStore
from mesto_est.models import MaxUser, NotificationOutbox, Offer, WebhookInbox
from mesto_est.participation.contracts import DomainError
from mesto_est.participation.service import ParticipationService


def stable_card(card, outbox_id):
    def button(value):
        command = decode(value.payload)
        key = uuid5(outbox_id, f"{command.action}:{command.resource_id}")
        return Button(value.text, f"v1:{command.action}:{command.resource_id.hex}:{key.hex}")

    return Card(card.text, tuple(tuple(button(b) for b in row) for row in card.buttons))


class Worker:
    def __init__(
        self,
        database,
        transport,
        *,
        max_attempts=8,
        lease_seconds=60,
        delivery_timeout=20,
        batch_size=20,
        offer_ttl_seconds=1200,
    ):
        if lease_seconds <= delivery_timeout + 5:
            raise ValueError("Lease must exceed delivery timeout plus 5 seconds")
        self.database, self.transport = database, transport
        self.queue = QueueStore(database, max_attempts=max_attempts, lease_seconds=lease_seconds)
        self.gateway = DatabaseParticipationGateway(database, offer_ttl_seconds=offer_ttl_seconds)
        self.service = ParticipationService(database, offer_ttl_seconds)
        self.delivery_timeout, self.batch_size = delivery_timeout, batch_size
        self.processor = InboxProcessor(database, self.queue, offer_ttl_seconds)
        self.expiration_cursor = None

    async def send_claim(self, claim):
        async with self.database.session() as tx:
            record = await tx.scalar(
                select(NotificationOutbox).where(*self.queue.owned(NotificationOutbox, claim))
            )
            if record is None:
                raise LostLease
            recipient = await tx.get(MaxUser, record.recipient_user_id)
        fields = {"resource_id": record.aggregate_id, "recipient_id": recipient.id}
        for name in ("correlation_id", "session_id"):
            try:
                fields[name] = UUID(record.payload[name])
            except (KeyError, ValueError, TypeError, AttributeError):
                pass  # Old pending rows predate correlation metadata.
        bind_log_context(**fields)
        if record.kind == "bot_reply":
            return await self.send_reply(record, recipient)
        kind = NOTIFICATION_RESOURCES.get(record.kind)
        if kind is None:
            raise ValueError("UNSUPPORTED_NOTIFICATION")
        view = await self.gateway.resource(Actor(recipient.id), kind, record.aggregate_id)
        if record.kind == "offer_created" and view.state != "OFFERED":
            return "SUPPRESSED", None
        mid = await self.transport.send(recipient.max_user_id, stable_card(render(view), record.id))
        return "SENT", mid

    async def send_reply(self, record, recipient):
        payload = record.payload
        saved = payload["card"]
        card = Card(
            saved["text"], tuple(tuple(Button(**b) for b in row) for row in saved["buttons"])
        )
        ref = payload.get("refresh")
        actor = Actor(recipient.id)
        if ref and ref["kind"] == "resource":
            # M6-M9 persisted lowercase session references. Keep pending rows readable.
            resource_type = (
                ResourceType.SESSION if ref["type"] == "session" else ResourceType(ref["type"])
            )
            card = render(await self.gateway.resource(actor, resource_type, UUID(ref["id"])))
        elif ref and ref["kind"] == "mine":
            views = await self.gateway.mine(actor)
            if views:
                card = render_list(views)
        card = stable_card(card, record.id)
        if payload.get("callback_id") and payload.get("can_edit"):
            try:
                await self.transport.answer(payload["callback_id"], card)
                return "SENT", None
            except MaxApiError as exc:
                if exc.retryable or (
                    exc.code != "MAX_REJECTED" and exc.status not in {400, 404, 405}
                ):
                    raise
        return "SENT", await self.transport.send(recipient.max_user_id, card)

    async def deliver_one(self, *, record_id=None):
        claim = await self.queue.claim(NotificationOutbox, record_id=record_id)
        if claim is None:
            return False
        if isinstance(claim, Exhausted):
            log_event("worker_result", outbox_id=claim.id, outcome="EXHAUSTED")
            return True
        with logging_scope(outbox_id=claim.id, attempts=claim.attempts):
            log_event("worker_claim", outcome="CLAIMED")
            await self._deliver_claim(claim)
        return True

    async def _deliver_claim(self, claim):
        try:
            async with asyncio.timeout(self.delivery_timeout):
                status, mid = await self.send_claim(claim)
            finished = await self.queue.finish(NotificationOutbox, claim, status, mid=mid)
            log_event("worker_result", outcome=status if finished else "LOST_LEASE")
        except LostLease:
            log_event("worker_result", outcome="LOST_LEASE")
        except MaxApiError as exc:
            await self._delivery_failed(claim, exc.code, exc.retryable)
        except TimeoutError:
            await self._delivery_failed(claim, "DELIVERY_TIMEOUT", True)
        except (ValueError, KeyError, TypeError, DomainError):
            await self._delivery_failed(claim, "INVALID_NOTIFICATION", False)
        except (SQLAlchemyError, OSError):
            await self._delivery_failed(claim, "BACKEND_UNAVAILABLE", True)

    async def _delivery_failed(self, claim, code, retryable):
        finished = await self.queue.fail(NotificationOutbox, claim, code, retryable=retryable)
        outcome = "PENDING" if retryable and claim.attempts < self.queue.max_attempts else "FAILED"
        log_event("worker_result", outcome=outcome if finished else "LOST_LEASE")

    async def process_one(self, *, record_id=None):
        claim = await self.queue.claim(WebhookInbox, record_id=record_id)
        if claim is None:
            return False
        if isinstance(claim, Exhausted):
            log_event("worker_result", inbox_id=claim.id, outcome="EXHAUSTED")
            return True
        with logging_scope(inbox_id=claim.id, correlation_id=claim.id, attempts=claim.attempts):
            log_event("worker_claim", outcome="CLAIMED")
            await self._process_claim(claim)
        return True

    async def _process_claim(self, claim):
        try:
            await self.processor.process(claim)
            log_event("worker_result", outcome="DONE")
        except LostLease:
            log_event("worker_result", outcome="LOST_LEASE")
        except (ValueError, KeyError, TypeError):
            await self._processing_failed(claim, "INVALID_UPDATE", False)
        except (SQLAlchemyError, OSError, TimeoutError):
            await self._processing_failed(claim, "BACKEND_UNAVAILABLE", True)

    async def _processing_failed(self, claim, code, retryable):
        finished = await self.queue.fail(WebhookInbox, claim, code, retryable=retryable)
        outcome = "PENDING" if retryable and claim.attempts < self.queue.max_attempts else "FAILED"
        log_event("worker_result", outcome=outcome if finished else "LOST_LEASE")

    async def expire_batch(self):
        async with self.database.session() as tx:
            query = (
                select(Offer.session_id)
                .where(Offer.status == "ACTIVE", Offer.expires_at <= func.clock_timestamp())
                .distinct()
                .order_by(Offer.session_id)
            )
            if self.expiration_cursor is not None:
                query = query.where(Offer.session_id > self.expiration_cursor)
            ids = (await tx.scalars(query.limit(self.batch_size))).all()
        self.expiration_cursor = ids[-1] if ids else None
        for session_id in ids:
            correlation_id = uuid4()
            try:
                await self.service.expire_offers(session_id, correlation_id=correlation_id)
                log_event(
                    "worker_result",
                    session_id=session_id,
                    correlation_id=correlation_id,
                    action="expire",
                    outcome="COMMITTED",
                )
            except (DomainError, SQLAlchemyError, OSError, TimeoutError):
                log_event(
                    "worker_expiration_failed",
                    session_id=session_id,
                    correlation_id=correlation_id,
                    action="expire",
                )
        return len(ids)

    async def tick(self):
        for operation in (self.process_one, self.deliver_one):
            for _ in range(self.batch_size):
                if not await operation():
                    break
        await self.expire_batch()

    async def run(self, stop: asyncio.Event, *, tick_seconds=1):
        async def loop(operation, batch):
            while not stop.is_set():
                try:
                    for _ in range(batch):
                        if stop.is_set() or not await operation():
                            break
                    log_event("worker_tick")
                except Exception:
                    # In-flight claims survive unexpected failures via the persisted lease.
                    log_event("worker_failed")
                try:
                    await asyncio.wait_for(stop.wait(), timeout=tick_seconds)
                except TimeoutError:
                    pass

        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(loop(self.process_one, self.batch_size))
            tasks.create_task(loop(self.deliver_one, self.batch_size))
            tasks.create_task(loop(self.expire_batch, 1))
