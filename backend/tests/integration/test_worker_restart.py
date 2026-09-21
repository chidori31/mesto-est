import asyncio
import os
import sys
from pathlib import Path

import pytest
from domain_helpers import change, invoke, rows

from mesto_est.models import Booking, NotificationOutbox

pytestmark = pytest.mark.integration


@pytest.mark.parametrize("crash_point,expected_sends", [("after-claim", 1), ("after-send", 2)])
async def test_killed_worker_process_recovers_lease_without_duplicate_business(
    world, tmp_path, crash_point, expected_sends
):
    await invoke(world, "book_session")
    probe = Path(__file__).with_name("worker_process_probe.py")
    output = tmp_path / "fake-max.jsonl"
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    first = await asyncio.create_subprocess_exec(
        sys.executable,
        str(probe),
        crash_point,
        str(output),
        env=env,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        async with asyncio.timeout(15):
            assert (await first.stdout.readline()).strip() == b"READY_TO_KILL"
        first.kill()  # real separate process termination after committed claim/send
        await first.communicate()
    finally:
        if first.returncode is None:
            first.kill()
            await first.communicate()
    assert (await rows(world, NotificationOutbox))[0].status == "PROCESSING"
    # Advance the stored deadline, not the wall clock; all reclaim SQL remains real PostgreSQL.
    await change(
        world, "UPDATE notification_outbox SET lease_until=clock_timestamp()-interval '1 second'"
    )
    second = await asyncio.create_subprocess_exec(
        sys.executable,
        str(probe),
        "deliver",
        str(output),
        env=env,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        async with asyncio.timeout(15):
            _, error = await second.communicate()
        assert second.returncode == 0, error.decode("utf-8", errors="replace")
    finally:
        if second.returncode is None:
            second.kill()
            await second.communicate()
    assert len(output.read_text(encoding="utf-8").splitlines()) == expected_sends
    record = (await rows(world, NotificationOutbox))[0]
    assert record.status == "SENT" and record.attempts == 2
    assert len(await rows(world, Booking)) == 1
