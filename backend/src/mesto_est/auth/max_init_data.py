"""MAX WebAppData validation, per dev.max.ru/docs/webapps/validation (2026-09-16)."""

import hashlib
import hmac
import json
import re
import time
from dataclasses import dataclass
from urllib.parse import unquote

from mesto_est.participation.contracts import DomainError


@dataclass(frozen=True)
class LaunchClaims:
    max_user_id: int
    auth_date: int
    start_param: str | None


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError
        result[key] = value
    return result


def validate_init_data(raw: str, token: str, *, now: int | None = None) -> LaunchClaims:
    try:
        if not raw or len(raw) > 16384 or not raw.isascii():
            raise ValueError
        fields = {}
        for pair in raw.split("&"):
            key, value = pair.split("=", 1)
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key) or key in fields:
                raise ValueError
            if re.search(r"%(?![0-9A-Fa-f]{2})", value):
                raise ValueError
            value = unquote(value, encoding="utf-8", errors="strict")  # '+' is literal, not space
            if "\n" in value or "\r" in value or "\x00" in value:
                raise ValueError
            fields[key] = value
        supplied = fields.pop("hash")
        if not re.fullmatch(r"[0-9a-f]{64}", supplied):
            raise ValueError
        canonical = "\n".join(f"{key}={value}" for key, value in sorted(fields.items()))
        secret = hmac.digest(b"WebAppData", token.encode("utf-8"), "sha256")
        expected = hmac.new(secret, canonical.encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, supplied):
            raise ValueError
        user = json.loads(fields["user"], object_pairs_hook=unique_object)
        user_id = user["id"]
        if type(user_id) is not int or not 0 < user_id < 2**63:
            raise ValueError
        if not re.fullmatch(r"[0-9]{1,12}", fields["auth_date"]):
            raise ValueError
        auth_date = int(fields["auth_date"])
        age = (int(time.time()) if now is None else now) - auth_date
        if age > 3600 or age < -30:
            raise DomainError("AUTH_EXPIRED", 401)
        return LaunchClaims(user_id, auth_date, fields.get("start_param"))
    except (ValueError, KeyError, TypeError, UnicodeError, RecursionError):
        raise DomainError("AUTH_INVALID", 401) from None
