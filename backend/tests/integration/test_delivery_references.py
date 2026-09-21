import pytest
from domain_helpers import rows
from test_outbox_worker import Transport, worker

from mesto_est.integrations.max.schemas import BotEvent
from mesto_est.messaging.inbox import InboxStore
from mesto_est.models import NotificationOutbox


@pytest.mark.parametrize("legacy", [False, True])
async def test_start_reply_refresh_accepts_canonical_and_legacy_session_type(world, legacy):
    event = BotEvent(
        kind="bot_started", timestamp=1, user_id=1, payload="s_" + world.session_id.hex
    )
    await InboxStore(world.db).save("e" * 64, event)
    w = worker(world)
    await w.process_one()
    reply = (await rows(world, NotificationOutbox))[0]
    assert reply.payload["refresh"]["type"] == "SESSION"
    if legacy:
        async with world.db.transaction() as tx:
            row = await tx.get(NotificationOutbox, reply.id)
            row.payload = {**row.payload, "refresh": {**row.payload["refresh"], "type": "session"}}
    transport = Transport()
    await worker(world, transport).deliver_one(record_id=reply.id)
    assert (await rows(world, NotificationOutbox))[0].status == "SENT"
    assert "Есть свободные места" in transport.sent[0][1].text
