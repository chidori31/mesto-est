from uuid import uuid4

import pytest
from domain_helpers import change, invariants, invoke, rows, waiting_offer

from mesto_est.models import (
    Booking,
    CommandReceipt,
    MaxUser,
    NotificationOutbox,
    Offer,
    WaitlistEntry,
)

pytestmark = pytest.mark.integration


class FakeMAX:
    def __init__(self):
        self.sent = []
        self.answers = []

    async def send(self, user_id, card):
        self.sent.append((user_id, card))
        return f"mid-{len(self.sent)}"

    async def answer(self, callback_id, card):
        self.answers.append((callback_id, card))


@pytest.fixture
def bot(world):
    from mesto_est.integrations.max.bot import BotHandler
    from mesto_est.integrations.max.gateway import DatabaseParticipationGateway

    transport = FakeMAX()
    handler = BotHandler(DatabaseParticipationGateway(world.db), transport)
    return handler, transport


def event(user, payload, *, kind="message_callback", editable=False):
    from mesto_est.integrations.max.schemas import BotEvent

    return BotEvent(
        kind=kind,
        timestamp=1700000000000,
        user_id=user,
        payload=payload,
        callback_id="keyboard-id" if kind == "message_callback" else None,
        can_edit=editable,
    )


def button(card, text):
    return next(b.payload for row in card.buttons for b in row if b.text == text)


def payload(action, resource):
    return f"v1:{action}:{resource.hex}:{uuid4().hex}"


async def test_full_bot_flow_uses_real_domain_and_notification_boundary(world, bot):
    from mesto_est.integrations.max.once import OneShotAdapter

    handler, max_api = bot
    await handler.handle(event(1, "s_" + world.session_id.hex, kind="bot_started"))
    await handler.handle(event(1, button(max_api.sent[-1][1], "Записаться")))
    assert "Вы записаны" in max_api.sent[-1][1].text
    cancellation = button(max_api.sent[-1][1], "Не смогу прийти")
    await handler.handle(event(2, "s_" + world.session_id.hex, kind="bot_started"))
    assert "Мест нет" in max_api.sent[-1][1].text
    await handler.handle(event(2, button(max_api.sent[-1][1], "Встать в очередь")))
    assert "Вы в очереди.\nЭто пока НЕ запись" in max_api.sent[-1][1].text
    assert len(await rows(world, Booking)) == 1
    await handler.handle(event(1, cancellation))
    outbox = next(n for n in await rows(world, NotificationOutbox) if n.kind == "offer_created")
    adapter = OneShotAdapter(world.db, handler, max_api)
    await adapter.deliver_once(outbox.id)
    recipient, card = max_api.sent[-1]
    assert recipient == 2 and "Место освободилось" in card.text
    assert "Подтвердите участие до" in card.text and "Europe/Moscow" in card.text
    accept = button(card, "Подтверждаю")
    assert button(card, "Не смогу")
    await handler.handle(event(2, accept, editable=True))
    assert "Вы записаны" in max_api.answers[-1][1].text
    assert len([b for b in await rows(world, Booking) if b.status == "CONFIRMED"]) == 1
    assert (await rows(world, WaitlistEntry))[0].status == "FULFILLED"
    assert (await rows(world, Offer))[0].status == "ACCEPTED"
    assert (
        next(n for n in await rows(world, NotificationOutbox) if n.id == outbox.id).status == "SENT"
    )
    await invariants(world)


async def test_duplicate_callback_keeps_command_identity_and_booking(world, bot):
    _, _, offer = await waiting_offer(world)
    handler, max_api = bot
    click = event(2, payload("accept", offer.id))
    await handler.handle(click)
    await handler.handle(click.model_copy(update={"timestamp": click.timestamp + 1}))
    bookings = [b for b in await rows(world, Booking) if b.source_offer_id == offer.id]
    assert len(bookings) == 1 and "Вы записаны" in max_api.sent[-1][1].text
    receipts = [r for r in await rows(world, CommandReceipt) if r.action == "accept_offer"]
    assert len(receipts) == 1
    await invoke(world, "cancel_booking", user=1, target=bookings[0].id)
    await handler.handle(click)
    assert "отмен" in max_api.sent[-1][1].text.lower()
    assert not [b for b in await rows(world, Booking) if b.status == "CONFIRMED"]
    await invariants(world)


async def test_stale_join_does_not_rejoin_after_leave(world, bot):
    handler, max_api = bot
    await invoke(world, "book_session")
    join = event(2, payload("join", world.session_id))
    await handler.handle(join)
    await handler.handle(event(2, button(max_api.sent[-1][1], "Выйти из очереди")))
    await handler.handle(join)
    assert len(await rows(world, WaitlistEntry)) == 1
    assert (await rows(world, WaitlistEntry))[0].status == "LEFT"
    assert "закрыта" in max_api.sent[-1][1].text


@pytest.mark.parametrize("action", ["decline", "accept"])
async def test_expired_offer_returns_honest_failure_and_commits_expiration(world, bot, action):
    _, _, offer = await waiting_offer(world)
    await change(
        world,
        "UPDATE offer SET created_at=clock_timestamp()-interval '2 seconds', "
        "expires_at=clock_timestamp()-interval '1 second' WHERE id=:id",
        id=offer.id,
    )
    handler, max_api = bot
    await handler.handle(event(2, payload(action, offer.id)))
    assert "Время подтверждения закончилось" in max_api.sent[-1][1].text
    assert (await rows(world, Offer))[0].status == "EXPIRED"
    assert not [b for b in await rows(world, Booking) if b.source_offer_id == offer.id]


async def test_decline_and_wrong_user_cannot_produce_booking(world, bot):
    _, _, offer = await waiting_offer(world)
    handler, max_api = bot
    await handler.handle(event(3, payload("accept", offer.id)))
    assert "не найден" in max_api.sent[-1][1].text
    assert (await rows(world, Offer))[0].status == "ACTIVE"
    await handler.handle(event(2, payload("decline", offer.id)))
    assert "отказались" in max_api.sent[-1][1].text
    assert (await rows(world, Offer))[0].status == "DECLINED"
    await handler.handle(event(2, payload("accept", offer.id)))
    assert "больше не активно" in max_api.sent[-1][1].text
    await invariants(world)


async def test_cancelled_session_has_no_participation_buttons(world, bot):
    await invoke(world, "cancel_session", user=3)
    handler, max_api = bot
    await handler.handle(event(2, "s_" + world.session_id.hex, kind="bot_started"))
    assert "Занятие отменено" in max_api.sent[-1][1].text
    assert all(
        b.text not in {"Записаться", "Встать в очередь"}
        for r in max_api.sent[-1][1].buttons
        for b in r
    )
    await handler.handle(event(2, payload("join", world.session_id)))
    assert "закрыто" in max_api.sent[-1][1].text
    assert not await rows(world, WaitlistEntry)


async def test_status_and_my_status_are_scoped_to_actor(world, bot):
    handler, max_api = bot
    await invoke(world, "book_session", user=0)
    await handler.handle(event(2, "/status", kind="message_created"))
    assert "пока нет" in max_api.sent[-1][1].text
    await handler.handle(event(1, "/status", kind="message_created"))
    assert "Вы записаны" in max_api.sent[-1][1].text
    assert len(await rows(world, Booking)) == 1


async def test_stop_updates_delivery_state_without_cancelling_participation(world, bot):
    handler, max_api = bot
    await invoke(world, "book_session")
    await handler.handle(event(1, None, kind="bot_stopped"))
    assert (
        next(u for u in await rows(world, MaxUser) if u.max_user_id == 1).delivery_state
        == "UNREACHABLE"
    )
    assert (await rows(world, Booking))[0].status == "CONFIRMED" and not max_api.sent


async def test_backend_error_never_claims_booking_succeeded(world, bot, monkeypatch):
    from sqlalchemy.exc import SQLAlchemyError

    from mesto_est.integrations.max.bot import BackendUnavailable
    from mesto_est.participation.service import ParticipationService

    async def broken(self, command):
        raise SQLAlchemyError("sql-password-canary")

    monkeypatch.setattr(ParticipationService, "execute", broken)
    handler, max_api = bot
    with pytest.raises(BackendUnavailable):
        await handler.handle(event(1, payload("book", world.session_id)))
    assert "Не удалось проверить результат" in max_api.sent[-1][1].text
    assert "sql-password-canary" not in max_api.sent[-1][1].text
    assert not await rows(world, Booking)


async def test_callback_answer_failure_falls_back_to_private_current_status(world, bot):
    from mesto_est.integrations.max.client import MaxApiError

    _, _, offer = await waiting_offer(world)
    handler, max_api = bot

    async def rejected(callback_id, card):
        raise MaxApiError("MAX_REJECTED")

    max_api.answer = rejected
    await handler.handle(event(2, payload("accept", offer.id), editable=True))
    assert max_api.sent[-1][0] == 2 and "Вы записаны" in max_api.sent[-1][1].text
    await invariants(world)


async def test_one_shot_inbox_processing_is_durable_and_duplicate_delivery_noop(world, bot):
    from mesto_est.integrations.max.once import OneShotAdapter
    from mesto_est.messaging.inbox import InboxStore
    from mesto_est.models import WebhookInbox

    handler, max_api = bot
    update = event(1, payload("book", world.session_id))
    inbox_id = await InboxStore(world.db).save("a" * 64, update)
    adapter = OneShotAdapter(world.db, handler, max_api)
    await adapter.process_once(inbox_id)
    await adapter.process_once(inbox_id)
    assert len(max_api.sent) == 1 and len(await rows(world, Booking)) == 1
    inbox = (await rows(world, WebhookInbox))[0]
    assert inbox.status == "DONE" and inbox.attempts == 1


async def test_max_failure_after_domain_commit_retains_inbox_for_safe_retry(world, bot):
    from mesto_est.integrations.max.client import MaxApiError
    from mesto_est.integrations.max.once import OneShotAdapter
    from mesto_est.messaging.inbox import InboxStore
    from mesto_est.models import WebhookInbox

    handler, max_api = bot
    inbox_id = await InboxStore(world.db).save(
        "b" * 64, event(1, payload("book", world.session_id))
    )
    adapter = OneShotAdapter(world.db, handler, max_api)
    send = max_api.send

    async def down(user_id, card):
        raise MaxApiError("MAX_TRANSPORT_ERROR", retryable=True)

    max_api.send = down
    with pytest.raises(MaxApiError):
        await adapter.process_once(inbox_id)
    assert len(await rows(world, Booking)) == 1
    inbox = (await rows(world, WebhookInbox))[0]
    assert inbox.status == "PENDING" and inbox.last_error_code == "MAX_TRANSPORT_ERROR"
    max_api.send = send
    await adapter.process_once(inbox_id)
    assert len(await rows(world, Booking)) == len(await rows(world, CommandReceipt)) == 1
    assert (await rows(world, WebhookInbox))[0].status == "DONE"


async def test_stale_offer_notification_is_suppressed_without_send(world, bot):
    from mesto_est.integrations.max.once import OneShotAdapter

    _, _, offer = await waiting_offer(world)
    await invoke(world, "decline_offer", user=1, target=offer.id)
    outbox = next(n for n in await rows(world, NotificationOutbox) if n.kind == "offer_created")
    handler, max_api = bot
    await OneShotAdapter(world.db, handler, max_api).deliver_once(outbox.id)
    assert not max_api.sent
    assert (
        next(n for n in await rows(world, NotificationOutbox) if n.id == outbox.id).status
        == "SUPPRESSED"
    )


async def test_notification_api_failure_preserves_pending_record_and_retry(world, bot):
    from mesto_est.integrations.max.client import MaxApiError
    from mesto_est.integrations.max.once import OneShotAdapter

    await waiting_offer(world)
    outbox = next(n for n in await rows(world, NotificationOutbox) if n.kind == "offer_created")
    handler, max_api = bot
    adapter = OneShotAdapter(world.db, handler, max_api)
    send = max_api.send

    async def down(user_id, card):
        raise MaxApiError("MAX_HTTP_ERROR", retryable=True, status=429)

    max_api.send = down
    with pytest.raises(MaxApiError):
        await adapter.deliver_once(outbox.id)
    assert (
        next(n for n in await rows(world, NotificationOutbox) if n.id == outbox.id).status
        == "PENDING"
    )
    max_api.send = send
    await adapter.deliver_once(outbox.id)
    await adapter.deliver_once(outbox.id)
    assert len(max_api.sent) == 1


async def test_refresh_after_leave_offers_new_join_without_replaying_old_command(world, bot):
    handler, max_api = bot
    await invoke(world, "book_session")
    await handler.handle(event(2, payload("join", world.session_id)))
    old_join = (await rows(world, WaitlistEntry))[0].id
    await handler.handle(event(2, button(max_api.sent[-1][1], "Выйти из очереди")))
    await handler.handle(event(2, button(max_api.sent[-1][1], "Статус")))
    await handler.handle(event(2, button(max_api.sent[-1][1], "Встать в очередь")))
    entries = await rows(world, WaitlistEntry)
    assert len(entries) == 2
    assert next(e for e in entries if e.id == old_join).status == "LEFT"
    assert len([e for e in entries if e.status == "WAITING"]) == 1
    await invariants(world)


async def test_due_offer_status_can_rejoin_via_domain_without_worker(world, bot):
    _, _, offer = await waiting_offer(world)
    await change(
        world,
        "UPDATE offer SET created_at=clock_timestamp()-interval '2 seconds', "
        "expires_at=clock_timestamp()-interval '1 second' WHERE id=:id",
        id=offer.id,
    )
    handler, max_api = bot
    await handler.handle(event(2, payload("status", world.session_id)))
    assert "Время подтверждения закончилось" in max_api.sent[-1][1].text
    await handler.handle(event(2, button(max_api.sent[-1][1], "Встать в очередь")))
    assert next(o for o in await rows(world, Offer) if o.id == offer.id).status == "EXPIRED"
    assert len(await rows(world, WaitlistEntry)) == 2
    await invariants(world)


async def test_invalid_button_has_safe_ux_without_domain_call(world, bot, monkeypatch):
    handler, max_api = bot

    async def unexpected(*args):
        pytest.fail("invalid button must not call a mutation")

    monkeypatch.setattr(handler.gateway, "execute", unexpected)
    await handler.handle(event(1, "v0:cancel:anything"))
    assert "устарела" in max_api.sent[-1][1].text
    assert not await rows(world, Booking)


async def test_network_send_holds_no_database_transaction(world, bot):
    from sqlalchemy import text

    handler, max_api = bot
    original_send = max_api.send

    async def send(user_id, card):
        # An independent writer can acquire NOWAIT while the network adapter is active.
        async with world.db.transaction() as tx:
            await tx.execute(
                text("SELECT id FROM event_session WHERE id=:id FOR UPDATE NOWAIT"),
                {"id": world.session_id},
            )
        return await original_send(user_id, card)

    max_api.send = send
    await handler.handle(event(1, payload("book", world.session_id)))
    assert "Вы записаны" in max_api.sent[-1][1].text


async def test_delayed_stop_hint_does_not_discard_current_offer(world, bot):
    from mesto_est.integrations.max.once import OneShotAdapter

    await waiting_offer(world)
    handler, max_api = bot
    started = event(2, None, kind="bot_started")
    await handler.handle(started)
    await handler.handle(
        event(2, None, kind="bot_stopped").model_copy(
            update={"timestamp": started.timestamp - 1000}
        )
    )
    max_api.sent.clear()
    record = next(n for n in await rows(world, NotificationOutbox) if n.kind == "offer_created")
    await OneShotAdapter(world.db, handler, max_api).deliver_once(record.id)
    assert len(max_api.sent) == 1 and "Место освободилось" in max_api.sent[0][1].text
    assert (
        next(n for n in await rows(world, NotificationOutbox) if n.id == record.id).status == "SENT"
    )
