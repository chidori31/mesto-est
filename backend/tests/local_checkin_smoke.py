"""Explicit disposable local test fixture, not product/demo bootstrap or MAX smoke."""

import asyncio
import hashlib
import hmac
import json
import os
import secrets
import sys
import time
from datetime import timedelta
from pathlib import Path
from urllib.parse import quote
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.engine import make_url

from mesto_est.auth.actor import Actor
from mesto_est.db import Database
from mesto_est.models import EventSession, MaxUser, Organization, OrganizerMembership, Pass, Venue
from mesto_est.participation.contracts import Action, Command
from mesto_est.participation.service import ParticipationService
from mesto_est.settings import Settings


async def main():
    url = os.environ["TEST_DATABASE_URL"]
    parsed = make_url(url)
    if parsed.host not in {"localhost", "127.0.0.1"} or not parsed.database.endswith("_test"):
        raise RuntimeError("Disposable local PostgreSQL required")
    db = Database(Settings(_env_file=None, database_url=url))
    try:
        async with db.transaction() as tx:
            now = await tx.scalar(select(func.clock_timestamp()))
            identity = int(time.time()) * 1000
            owner = MaxUser(max_user_id=identity)
            coordinator = MaxUser(max_user_id=identity + 1)
            org = Organization(name="M8 LOCAL TEST", is_demo=True)
            tx.add_all([owner, coordinator, org])
            await tx.flush()
            venue = Venue(
                organization_id=org.id,
                name="Творческий павильон · DEMO",
                address="Казань, тестовая площадка",
            )
            tx.add(venue)
            await tx.flush()
            event = EventSession(
                organization_id=org.id,
                venue_id=venue.id,
                title="Гончарный мастер-класс",
                capacity=1,
                status="OPEN",
                starts_at=now + timedelta(days=1),
                ends_at=now + timedelta(days=1, hours=1),
                instructions="Покажите QR или назовите короткий код координатору.",
                is_demo=True,
            )
            tx.add_all([event, OrganizerMembership(organization_id=org.id, user_id=coordinator.id)])
            await tx.flush()
        booking = await ParticipationService(db).execute(
            Command(Action.BOOK_SESSION, Actor(owner.id), event.id, uuid4())
        )
        async with db.session() as tx:
            credential = await tx.scalar(select(Pass).where(Pass.booking_id == booking.resource_id))
        secret = secrets.token_urlsafe(32)

        def signed(user, route):
            fields = {
                "auth_date": str(int(time.time())),
                "user": json.dumps({"id": user}),
                "start_param": route,
            }
            key = hmac.digest(b"WebAppData", secret.encode(), "sha256")
            digest = hmac.new(
                key,
                "\n".join(f"{k}={v}" for k, v in sorted(fields.items())).encode(),
                hashlib.sha256,
            ).hexdigest()
            return (
                "&".join(f"{k}={quote(v, safe='')}" for k, v in fields.items()) + "&hash=" + digest
            )

        await asyncio.to_thread(
            Path(sys.argv[1]).write_text,
            json.dumps(
                {
                    "server_token": secret,
                    "owner_init": signed(identity, "b_" + booking.resource_id.hex),
                    "coordinator_init": signed(identity + 1, "c_" + event.id.hex),
                    "token": credential.token,
                    "short_code": credential.short_code,
                    "booking_id": str(booking.resource_id),
                    "session_id": str(event.id),
                }
            ),
            encoding="utf-8",
        )
        print("Disposable M8 smoke fixture ready; credentials not printed")
    finally:
        await db.close()


if __name__ == "__main__":
    asyncio.run(main())
