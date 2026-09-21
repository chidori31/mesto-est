"""Manual single-record execution through the M6 claim/fencing protocol."""

import argparse
import asyncio
import logging
from uuid import UUID

from mesto_est.db import Database
from mesto_est.integrations.max.client import MaxBotClient
from mesto_est.logging import configure_logging, log_event
from mesto_est.messaging.rate_limit import DatabaseRateLimiter
from mesto_est.messaging.worker import Worker
from mesto_est.settings import Settings


async def run_once(settings: Settings, operation: str, record_id: UUID) -> None:
    database = Database(settings)
    try:
        async with MaxBotClient(
            settings.max_bot_token,
            ca_file=settings.max_ca_bundle,
            limiter=DatabaseRateLimiter(database),
        ) as client:
            adapter = Worker(
                database,
                client,
                offer_ttl_seconds=settings.offer_ttl_seconds,
                max_attempts=settings.worker_max_attempts,
                lease_seconds=settings.worker_lease_seconds,
                delivery_timeout=settings.worker_delivery_timeout_seconds,
            )
            if operation == "process-inbox":
                await adapter.process_one(record_id=record_id)
            elif operation == "deliver-notification":
                await adapter.deliver_one(record_id=record_id)
            else:
                raise ValueError("UNKNOWN_OPERATION")
    finally:
        await database.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("process-inbox", "deliver-notification"))
    parser.add_argument("record_id", type=UUID)
    args = parser.parse_args(argv)
    configure_logging("INFO")
    try:
        settings = Settings()
        if settings.max_bot_token is None:
            log_event("configuration_invalid", level=logging.ERROR)
            return 1
        configure_logging(settings.log_level)
        asyncio.run(run_once(settings, args.operation, args.record_id))
    except Exception:
        # No exception strings: they may contain credentials or transport/SQL internals.
        log_event("max_delivery_failed", level=logging.ERROR)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
