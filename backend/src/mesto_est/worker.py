"""Run the durable PostgreSQL worker independently from the FastAPI process."""

import argparse
import asyncio
import signal

from mesto_est.db import Database
from mesto_est.integrations.max.client import MaxBotClient
from mesto_est.logging import configure_logging, log_event
from mesto_est.messaging.rate_limit import DatabaseRateLimiter
from mesto_est.messaging.worker import Worker
from mesto_est.settings import Settings


async def run(settings: Settings, *, once=False, expiration_only=False):
    database = Database(settings)
    stop = asyncio.Event()
    previous = {}
    try:
        for kind in (signal.SIGINT, signal.SIGTERM):
            previous[kind] = signal.signal(kind, lambda *_: stop.set())
        options = dict(
            max_attempts=settings.worker_max_attempts,
            lease_seconds=settings.worker_lease_seconds,
            delivery_timeout=settings.worker_delivery_timeout_seconds,
            batch_size=settings.worker_batch_size,
            offer_ttl_seconds=settings.offer_ttl_seconds,
        )
        log_event("worker_started")
        if expiration_only:
            worker = Worker(database, None, **options)
            if once:
                await worker.expire_batch()
            else:
                while not stop.is_set():
                    try:
                        await worker.expire_batch()
                        log_event("worker_tick")
                    except Exception:
                        log_event("worker_failed")
                    try:
                        await asyncio.wait_for(stop.wait(), settings.worker_tick_seconds)
                    except TimeoutError:
                        pass
        else:
            async with MaxBotClient(
                settings.max_bot_token,
                ca_file=settings.max_ca_bundle,
                limiter=DatabaseRateLimiter(database),
            ) as client:
                worker = Worker(database, client, **options)
                if once:
                    await worker.tick()
                else:
                    await worker.run(stop, tick_seconds=settings.worker_tick_seconds)
    finally:
        for kind, handler in previous.items():
            signal.signal(kind, handler)
        await database.close()
        log_event("worker_stopped")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true", help="Run one bounded cycle, then exit")
    parser.add_argument(
        "--expiration-only", action="store_true", help="Process expiration without MAX credentials"
    )
    args = parser.parse_args(argv)
    configure_logging("INFO")
    try:
        settings = Settings()
        if not args.expiration_only and settings.max_bot_token is None:
            log_event("configuration_invalid")
            return 1
        configure_logging(settings.log_level)
        asyncio.run(run(settings, once=args.once, expiration_only=args.expiration_only))
    except KeyboardInterrupt:
        return 0
    except Exception:
        log_event("worker_failed")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
