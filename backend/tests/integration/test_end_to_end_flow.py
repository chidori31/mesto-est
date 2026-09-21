"""Real API/auth/PostgreSQL/worker; only the outbound MAX HTTP socket is stubbed."""

import json
import time
from uuid import uuid4

import httpx
import pytest
from domain_helpers import change, invariants, rows
from pydantic import SecretStr

from mesto_est.integrations.max.client import MaxBotClient
from mesto_est.main import create_app
from mesto_est.messaging.worker import Worker
from mesto_est.models import (
    AuditLog,
    Booking,
    CheckIn,
    NotificationOutbox,
    Offer,
    Pass,
    WaitlistEntry,
    WebhookInbox,
)
from tests.security.test_init_data import TOKEN, signed

SECRET = "m10-synthetic-webhook-secret-not-real"


def auth(user):
    return {
        "X-Max-Init-Data": signed(
            {"auth_date": str(int(time.time())), "user": json.dumps({"id": user})}
        )
    }


class NoWait:
    async def acquire(self):
        pass


class Wire:
    def __init__(self):
        self.sent = []
        self.failure = None

    def __call__(self, request):
        assert request.url.host == "platform-api2.max.ru"
        assert request.headers["Authorization"] == TOKEN
        assert request.url.path in {"/messages", "/answers"}
        if self.failure == "timeout":
            raise httpx.ReadTimeout("private-upstream-canary", request=request)
        if self.failure:
            return httpx.Response(self.failure, json={"error": "private-upstream-canary"})
        body = json.loads(request.content)
        if request.url.path == "/answers":
            assert set(body) == {"message"}
            body = body["message"]
            self.sent.append((request.url.params["callback_id"], body))
            return httpx.Response(200, json={"success": True})
        assert set(body) == {"text", "attachments"}
        self.sent.append((int(request.url.params["user_id"]), body))
        return httpx.Response(200, json={"message": {"body": {"mid": f"m{len(self.sent)}"}}})

    def button(self, label):
        return next(
            button["payload"]
            for attachment in self.sent[-1][1]["attachments"]
            for row in attachment["payload"]["buttons"]
            for button in row
            if button["text"] == label
        )


@pytest.mark.parametrize("failure", ["timeout", 503, 429, 400])
async def test_full_http_bot_waitlist_pass_checkin_with_max_failure(
    world, settings, failure, capsys
):
    config = settings.model_copy(
        update={"max_bot_token": SecretStr(TOKEN), "max_webhook_secret": SecretStr(SECRET)}
    )
    app = create_app(config)
    app.state.settings = config
    app.state.database = world.db
    assert not app.dependency_overrides  # exercise signed actor resolution, not a privileged bypass
    wire = Wire()
    async with MaxBotClient(
        SecretStr(TOKEN), transport=httpx.MockTransport(wire), limiter=NoWait()
    ) as max_client:
        w = Worker(world.db, max_client)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as api:

            async def interaction(user, payload, *, start=False):
                event = {
                    "update_type": "bot_started" if start else "message_callback",
                    "timestamp": int(time.time() * 1000),
                }
                if start:
                    event.update(user={"user_id": user}, chat_id=user, payload=payload)
                else:
                    event.update(
                        callback={
                            "timestamp": event["timestamp"],
                            "user": {"user_id": user},
                            "callback_id": str(uuid4()),
                            "payload": payload,
                        },
                        message={"recipient": {"chat_type": "dialog"}},
                    )
                before = len(await rows(world, WebhookInbox))
                for _ in range(2):
                    response = await api.post(
                        "/integrations/max/webhook",
                        json=event,
                        headers={"X-Max-Bot-Api-Secret": SECRET},
                    )
                    assert response.status_code == 200 and response.json() == {"ok": True}
                assert len(await rows(world, WebhookInbox)) == before + 1
                assert await w.process_one()
                inbox = (await rows(world, WebhookInbox))[-1]
                assert inbox.status == "DONE"
                reply = next(
                    n
                    for n in await rows(world, NotificationOutbox)
                    if n.kind == "bot_reply" and n.aggregate_id == inbox.id
                )
                assert await w.deliver_one(record_id=reply.id)
                delivered = next(
                    n for n in await rows(world, NotificationOutbox) if n.id == reply.id
                )
                assert delivered.status == "SENT", delivered.last_error_code
                assert wire.sent[-1][0] == (user if start else event["callback"]["callback_id"])
                await invariants(world)

            await interaction(1, "s_" + world.session_id.hex, start=True)
            await interaction(1, wire.button("Записаться"))
            initial = (await rows(world, Booking))[0]
            assert initial.status == "CONFIRMED"
            await interaction(2, "s_" + world.session_id.hex, start=True)
            assert "Мест нет" in wire.sent[-1][1]["text"]
            join = wire.button("Встать в очередь")
            await interaction(2, join)
            await interaction(2, join)  # new callback delivery, same business command
            assert len(await rows(world, WaitlistEntry)) == 1
            assert "Это пока НЕ запись" in wire.sent[-1][1]["text"]

            headers = {**auth(1), "Idempotency-Key": str(uuid4())}
            for _ in range(2):
                result = await api.post(f"/api/bookings/{initial.id}/cancel", headers=headers)
                assert result.status_code == 200
                assert set(result.json()) == {"resource_type", "resource_id", "status"}
                assert result.json()["status"] == "CANCELLED"
            offer = (await rows(world, Offer))[0]
            notice = next(
                n for n in await rows(world, NotificationOutbox) if n.kind == "offer_created"
            )
            assert await w.deliver_one(record_id=notice.id)
            assert wire.sent[-1][0] == 2 and "Подтвердите участие до" in wire.sent[-1][1]["text"]
            accept = wire.button("Подтверждаю")
            await interaction(3, accept)  # another authenticated MAX actor cannot accept
            assert len(await rows(world, Booking)) == 1
            await interaction(2, accept)
            await interaction(2, accept)
            accepted = next(b for b in await rows(world, Booking) if b.status == "CONFIRMED")
            assert accepted.source_offer_id == offer.id and accepted.user_id == world.users[1]
            assert len(await rows(world, Booking)) == 2
            assert (await rows(world, Offer))[0].status == "ACCEPTED"
            assert (await rows(world, WaitlistEntry))[0].status == "FULFILLED"
            assert (
                len([a for a in await rows(world, AuditLog) if a.event_type == "offer_accepted"])
                == 1
            )

            # Actual MaxBotClient classifies wire failures; worker persists the result.
            confirmation = next(
                n
                for n in await rows(world, NotificationOutbox)
                if n.kind == "booking_confirmed" and n.aggregate_id == accepted.id
            )
            wire.failure = failure
            assert await w.deliver_one(record_id=confirmation.id)
            failed = next(
                n for n in await rows(world, NotificationOutbox) if n.id == confirmation.id
            )
            assert failed.status == ("FAILED" if failure == 400 else "PENDING")
            assert failed.attempts == 1 and failed.last_error_code in {
                "MAX_TRANSPORT_ERROR",
                "MAX_HTTP_ERROR",
            }
            assert "private-upstream" not in failed.last_error_code
            assert (
                next(b for b in await rows(world, Booking) if b.id == accepted.id).status
                == "CONFIRMED"
            )
            wire.failure = None
            if failure != 400:
                await change(
                    world,
                    "UPDATE notification_outbox SET next_attempt_at=clock_timestamp()"
                    "-interval '1 second' WHERE id=:id",
                    id=confirmation.id,
                )
                assert await Worker(world.db, max_client).deliver_one(record_id=confirmation.id)
                assert (
                    next(
                        n for n in await rows(world, NotificationOutbox) if n.id == confirmation.id
                    ).status
                    == "SENT"
                )
            else:
                assert not await Worker(world.db, max_client).deliver_one(record_id=confirmation.id)

            owned = await api.get("/api/me/bookings", headers=auth(2))
            assert owned.status_code == 200 and owned.headers["cache-control"] == "no-store"
            assert owned.json()["auth_mode"] == "max"
            assert [b["id"] for b in owned.json()["items"]] == [str(accepted.id)]
            path = f"/api/me/bookings/{accepted.id}/pass"
            assert (await api.get(path, headers=auth(1))).status_code == 404
            credential = (await api.get(path, headers=auth(2))).json()
            assert set(credential) == {
                "booking_id",
                "status",
                "booking",
                "token",
                "short_code",
                "check_in",
            }
            assert credential["status"] == "VALID" and len(credential["token"]) == 32
            check = f"/api/check-in/sessions/{world.session_id}"
            assert (
                await api.post(
                    check, json={"short_code": credential["short_code"]}, headers=auth(2)
                )
            ).status_code == 403
            first = await api.post(
                check, json={"short_code": credential["short_code"]}, headers=auth(4)
            )
            replay = await api.post(check, json={"token": credential["token"]}, headers=auth(4))
            assert first.status_code == 201 and replay.status_code == 200
            assert first.json()["check_in"] == replay.json()["check_in"]
            assert replay.json()["status"] == "ALREADY_CHECKED_IN"
            assert len(await rows(world, CheckIn)) == 1
            after = (await api.get(path, headers=auth(2))).json()
            assert (
                after["status"] == "USED" and after["token"] is None and after["short_code"] is None
            )
            detail = (
                await api.get(f"/api/admin/sessions/{world.session_id}", headers=auth(4))
            ).json()
            assert (
                detail["confirmed"],
                detail["active_offers"],
                detail["waitlisted"],
                detail["checked_in"],
            ) == (1, 0, 0, 1)
            assert len(await rows(world, Pass)) == 2
            assert next(p for p in await rows(world, Pass) if p.booking_id == initial.id).revoked_at
            await invariants(world)
            logs = [
                json.loads(line)
                for line in capsys.readouterr().out.splitlines()
                if line.startswith("{")
            ]
            accepted_audit = next(
                a for a in await rows(world, AuditLog) if a.event_type == "offer_accepted"
            )
            assert accepted_audit.correlation_id in {i.id for i in await rows(world, WebhookInbox)}
            assert confirmation.payload["correlation_id"] == str(accepted_audit.correlation_id)
            delivery_logs = [line for line in logs if line.get("outbox_id") == str(confirmation.id)]
            assert any(
                line["event"] == "worker_result" and line.get("outcome") in {"PENDING", "FAILED"}
                for line in delivery_logs
            )
            assert any(
                line.get("correlation_id") == str(accepted_audit.correlation_id)
                for line in delivery_logs
            )
            encoded = json.dumps(logs)
            assert TOKEN not in encoded and SECRET not in encoded
            assert credential["token"] not in encoded and credential["short_code"] not in encoded
