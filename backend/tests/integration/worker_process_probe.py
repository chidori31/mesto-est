"""Subprocess crash/restart probe using production claims/delivery and a local fake MAX."""

import asyncio
import json
import sys
from pathlib import Path

from mesto_est.db import Database
from mesto_est.messaging.queue import QueueStore
from mesto_est.messaging.worker import Worker
from mesto_est.models import NotificationOutbox
from mesto_est.settings import Settings


class FileTransport:
    def __init__(self, path):
        self.path = Path(path)

    async def send(self, user_id, card):
        with self.path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps({"user_id": user_id, "text": card.text}) + "\n")
        return "probe-mid"


async def main():
    database = Database(Settings())
    try:
        worker = Worker(database, FileTransport(sys.argv[2]))
        if sys.argv[1] == "deliver":
            await worker.deliver_one()
        else:
            claim = await QueueStore(database).claim(NotificationOutbox)
            if sys.argv[1] == "after-send":
                await worker.send_claim(claim)
            print("READY_TO_KILL", flush=True)
            await asyncio.Event().wait()
    finally:
        await database.close()


if __name__ == "__main__":
    asyncio.run(main())
