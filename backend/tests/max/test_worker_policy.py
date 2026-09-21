import asyncio

import httpx
import pytest
from pydantic import SecretStr, ValidationError

from mesto_est.integrations.max.client import MaxApiError, MaxBotClient
from mesto_est.integrations.max.presentation import Card
from mesto_est.messaging.retry import backoff
from mesto_est.settings import Settings


@pytest.mark.parametrize(
    "attempt,minimum,maximum", [(1, 1, 2), (2, 2, 4), (8, 128, 256), (20, 150, 300)]
)
def test_equal_jitter_exponential_backoff_is_bounded(attempt, minimum, maximum):
    assert all(minimum <= backoff(attempt) <= maximum for _ in range(50))


@pytest.mark.parametrize("exception", [httpx.ConnectError, httpx.ReadTimeout, httpx.ConnectTimeout])
async def test_connection_and_timeout_are_retryable_without_internal_resend(exception):
    calls = []

    def send(request):
        calls.append(request)
        raise exception("secret-canary", request=request)

    async with MaxBotClient(SecretStr("test"), transport=httpx.MockTransport(send)) as client:
        with pytest.raises(MaxApiError) as error:
            await client.send(1, Card("test"))
    assert error.value.retryable and len(calls) == 1
    assert "secret-canary" not in str(error.value)


def test_worker_config_rejects_lease_shorter_than_attempt_budget():
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            database_url="postgresql://user@localhost/test",
            worker_lease_seconds=10,
            worker_delivery_timeout_seconds=20,
        )


async def test_background_loops_stop_and_keep_expiration_independent():
    from mesto_est.messaging.worker import Worker

    stopped = asyncio.Event()
    seen = set()
    w = object.__new__(Worker)
    w.batch_size = 1

    async def inbox():
        seen.add("inbox")
        return False

    async def deliver():
        seen.add("delivery")
        await stopped.wait()  # slow MAX cannot prevent expiration loop
        return True

    async def expire():
        seen.add("expiration")
        stopped.set()
        return 0

    w.process_one, w.deliver_one, w.expire_batch = inbox, deliver, expire
    async with asyncio.timeout(2):
        await w.run(stopped, tick_seconds=0.01)
    assert seen == {"inbox", "delivery", "expiration"}
