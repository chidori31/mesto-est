import asyncio
import hashlib
import hmac
import json

from fastapi import APIRouter, Request
from sqlalchemy.exc import SQLAlchemyError

from mesto_est.errors import error_response
from mesto_est.integrations.max.schemas import InvalidUpdate, parse_update
from mesto_est.logging import log_event
from mesto_est.messaging.inbox import InboxStore

router = APIRouter(prefix="/integrations/max", tags=["MAX webhook"])


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InvalidUpdate
        result[key] = value
    return result


def invalid_constant(value):
    raise InvalidUpdate


@router.post("/webhook")
async def webhook(request: Request):
    secret = request.app.state.settings.max_webhook_secret
    if secret is None:
        return error_response(503, "MAX_WEBHOOK_NOT_CONFIGURED")
    supplied = request.headers.getlist("X-Max-Bot-Api-Secret")
    if len(supplied) != 1 or not hmac.compare_digest(
        supplied[0].encode("utf-8"), secret.get_secret_value().encode("utf-8")
    ):
        return error_response(403, "INVALID_WEBHOOK_SECRET")
    raw = bytearray()
    try:
        async with asyncio.timeout(5):
            async for chunk in request.stream():
                raw.extend(chunk)
                if len(raw) > 65536:
                    return error_response(413, "UPDATE_TOO_LARGE")
    except TimeoutError:
        return error_response(408, "UPDATE_READ_TIMEOUT")
    try:
        data = json.loads(raw, object_pairs_hook=unique_object, parse_constant=invalid_constant)
        event = parse_update(data)
        canonical = json.dumps(
            data, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
        )
        digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    except (ValueError, UnicodeError, RecursionError):
        return error_response(400, "INVALID_MAX_UPDATE")
    if event is None:
        log_event("max_update_ignored")
        return {"ok": True}
    try:
        inbox_id = await InboxStore(request.app.state.database).save(digest, event)
    except (SQLAlchemyError, OSError, TimeoutError):
        log_event("max_inbox_unavailable")
        return error_response(503, "MAX_INBOX_UNAVAILABLE")
    log_event("max_update_accepted", inbox_id=inbox_id)
    return {"ok": True}
