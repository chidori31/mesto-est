from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

UserId = Annotated[int, Field(strict=True, gt=0, lt=2**63)]
Timestamp = Annotated[int, Field(strict=True, ge=0, lt=2**63)]


class InvalidUpdate(ValueError):
    def __init__(self):
        super().__init__("INVALID_MAX_UPDATE")


class BotEvent(BaseModel):
    """Minimal trusted-channel event. Neither profile nor original message is retained."""

    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)
    kind: Literal["bot_started", "bot_stopped", "message_created", "message_callback"]
    timestamp: Timestamp
    user_id: UserId
    payload: str | None = Field(default=None, max_length=4000)
    callback_id: str | None = Field(default=None, min_length=1, max_length=1024)
    can_edit: bool = False


def parse_update(data: dict) -> BotEvent | None:
    try:
        if not isinstance(data, dict) or not isinstance(data.get("update_type"), str):
            raise InvalidUpdate
        kind = data["update_type"]
        if kind not in {"bot_started", "bot_stopped", "message_created", "message_callback"}:
            return None
        payload, callback_id, can_edit = None, None, False
        if kind == "message_callback":
            callback = data["callback"]
            user = callback["user"]
            payload, callback_id = callback.get("payload"), callback["callback_id"]
            if not isinstance(callback_id, str) or not callback_id.strip():
                raise InvalidUpdate
            message = data.get("message")
            if message is not None:
                if message["recipient"]["chat_type"] != "dialog":
                    return None
                can_edit = True
        elif kind == "message_created":
            message = data["message"]
            if message["recipient"]["chat_type"] != "dialog" or not message.get("sender"):
                return None
            user = message["sender"]
            body = message.get("body")
            payload = body.get("text") if body else None
        else:
            user = data["user"]
            payload = data.get("payload") if kind == "bot_started" else None
        if user.get("is_bot") is True:
            return None
        return BotEvent(
            kind=kind,
            timestamp=data["timestamp"],
            user_id=user["user_id"],
            payload=payload,
            callback_id=callback_id,
            can_edit=can_edit,
        )
    except (KeyError, TypeError, AttributeError, ValidationError):
        raise InvalidUpdate from None
