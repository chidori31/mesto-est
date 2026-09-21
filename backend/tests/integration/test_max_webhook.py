import json

import httpx
import pytest
from domain_helpers import rows
from pydantic import SecretStr

from mesto_est.main import create_app
from mesto_est.models import Booking, WebhookInbox

pytestmark = pytest.mark.integration
SECRET = "webhook-test-secret-32-characters-long"


@pytest.fixture
async def webhook(world, settings):
    app = create_app(settings)
    app.state.database = world.db
    app.state.settings = settings.model_copy(update={"max_webhook_secret": SecretStr(SECRET)})
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield client


def start(world):
    return {
        "update_type": "bot_started",
        "timestamp": 1700000000000,
        "chat_id": 123,
        "user": {"user_id": 1, "first_name": "profile-canary"},
        "payload": "s_" + world.session_id.hex,
    }


async def test_webhook_commits_minimal_inbox_before_ack_and_deduplicates(webhook, world):
    event = start(world)
    headers = {"X-Max-Bot-Api-Secret": SECRET}
    assert (
        await webhook.post("/integrations/max/webhook", json=event, headers=headers)
    ).status_code == 200
    stored = await rows(world, WebhookInbox)  # independent connection sees committed row
    assert len(stored) == 1 and stored[0].status == "PENDING"
    assert "profile-canary" not in json.dumps(stored[0].normalized_event)
    assert not await rows(world, Booking)  # ingress never executes domain
    event = dict(reversed(list(event.items())))  # canonical object hash, not raw byte hash
    assert (
        await webhook.post("/integrations/max/webhook", json=event, headers=headers)
    ).status_code == 200
    assert len(await rows(world, WebhookInbox)) == 1


@pytest.mark.parametrize("secret", [None, "incorrect"])
async def test_webhook_rejects_untrusted_channel_without_saving(secret, webhook, world):
    headers = {"X-Max-Bot-Api-Secret": secret} if secret else {}
    response = await webhook.post("/integrations/max/webhook", json=start(world), headers=headers)
    assert response.status_code == 403 and not await rows(world, WebhookInbox)


@pytest.mark.parametrize(
    "body,expected",
    [
        ('{"update_type":"message_callback"}', 400),
        ('{"update_type":"bot_started","update_type":"future"}', 400),
        ("{", 400),
        ('{"x":NaN}', 400),
        (" " * 65537, 413),
    ],
    ids=["missing-fields", "duplicate-keys", "broken-json", "nan", "oversized"],
)
async def test_bad_payloads_do_not_enter_inbox(body, expected, webhook, world):
    response = await webhook.post(
        "/integrations/max/webhook", content=body, headers={"X-Max-Bot-Api-Secret": SECRET}
    )
    assert response.status_code == expected and not await rows(world, WebhookInbox)
    assert "Traceback" not in response.text


async def test_unknown_authentic_event_acknowledged_without_raw_storage(webhook, world):
    response = await webhook.post(
        "/integrations/max/webhook",
        json={"update_type": "future"},
        headers={"X-Max-Bot-Api-Secret": SECRET},
    )
    assert response.status_code == 200 and not await rows(world, WebhookInbox)


async def test_inbox_storage_failure_does_not_acknowledge_delivery(webhook, world, monkeypatch):
    from sqlalchemy.exc import SQLAlchemyError

    from mesto_est.messaging.inbox import InboxStore

    async def unavailable(self, digest, event):
        raise SQLAlchemyError("sql-secret-canary")

    monkeypatch.setattr(InboxStore, "save", unavailable)
    response = await webhook.post(
        "/integrations/max/webhook", json=start(world), headers={"X-Max-Bot-Api-Secret": SECRET}
    )
    assert response.status_code == 503
    assert "sql-secret-canary" not in response.text
    assert not await rows(world, WebhookInbox)
