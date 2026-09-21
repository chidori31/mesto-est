import re
from dataclasses import dataclass
from uuid import UUID, uuid4


class InvalidButton(ValueError):
    pass


@dataclass(frozen=True)
class ButtonCommand:
    action: str
    resource_id: UUID
    command_id: UUID


def encode(action, resource_id):
    return f"v1:{action}:{resource_id.hex}:{uuid4().hex}"


def decode(payload):
    match = re.fullmatch(
        r"v1:(book|join|leave|accept|decline|cancel|status):([a-f0-9]{32}):([a-f0-9]{32})",
        payload or "",
    )
    if not match:
        raise InvalidButton
    action, resource, command = match.groups()
    return ButtonCommand(action, UUID(hex=resource), UUID(hex=command))


def start_session(payload):
    match = re.fullmatch(r"s_([a-f0-9]{32})", payload or "")
    if not match:
        raise InvalidButton
    return UUID(hex=match[1])
