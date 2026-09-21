import asyncio
import logging

from alembic.runtime.migration import MigrationContext
from fastapi import APIRouter, Request
from sqlalchemy import text

from mesto_est.errors import error_response
from mesto_est.logging import log_event

router = APIRouter()


@router.get("/health")
async def health():
    return {"status": "ok"}


@router.get("/ready")
async def ready(request: Request):
    try:
        async with asyncio.timeout(request.app.state.settings.readiness_timeout_seconds):
            async with request.app.state.database.engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
                current = await connection.run_sync(
                    lambda conn: set(MigrationContext.configure(conn).get_current_heads())
                )
                if current != request.app.state.expected_heads:
                    log_event("schema_not_ready", level=logging.WARNING)
                    return error_response(503, "NOT_READY")
    except Exception:
        log_event("database_not_ready", level=logging.WARNING)
        return error_response(503, "NOT_READY")
    return {"status": "ready"}
