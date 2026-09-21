import hmac

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from mesto_est.auth.actor import Actor
from mesto_est.auth.max_init_data import validate_init_data
from mesto_est.logging import bind_log_context
from mesto_est.models import MaxUser
from mesto_est.participation.contracts import DomainError


async def get_actor(request: Request) -> Actor:
    settings = request.app.state.settings
    signed, dev = request.headers.getlist("X-Max-Init-Data"), request.headers.getlist("X-Dev-Auth")
    if len(signed) > 1 or len(dev) > 1 or (signed and dev):
        raise DomainError("AUTH_INVALID", 401)
    request.state.start_param = None
    if signed and settings.max_bot_token is not None:
        claims = validate_init_data(signed[0], settings.max_bot_token.get_secret_value())
        max_user_id = claims.max_user_id
        request.state.auth_mode = "max"
        request.state.start_param = claims.start_param
    elif dev and settings.dev_auth_enabled:
        forwarded = any(k == "forwarded" or k.startswith("x-forwarded-") for k in request.headers)
        origin = request.headers.get("origin")
        if (
            settings.app_env != "development"
            or request.client is None
            or request.client.host not in {"127.0.0.1", "::1"}
            or request.url.hostname not in {"127.0.0.1", "localhost", "::1"}
            or forwarded
            or origin not in {None, "http://127.0.0.1:5173", "http://localhost:5173"}
            or not hmac.compare_digest(
                dev[0].encode(), settings.dev_auth_secret.get_secret_value().encode()
            )
        ):
            raise DomainError("AUTH_INVALID", 401)
        max_user_id = settings.dev_max_user_id
        request.state.auth_mode = "dev"
    else:
        raise DomainError("AUTHENTICATION_REQUIRED", 401)
    async with request.app.state.database.transaction() as tx:
        await tx.execute(
            insert(MaxUser)
            .values(max_user_id=max_user_id)
            .on_conflict_do_nothing(index_elements=[MaxUser.max_user_id])
        )
        user_id = await tx.scalar(select(MaxUser.id).where(MaxUser.max_user_id == max_user_id))
    bind_log_context(actor_id=user_id)
    return Actor(user_id)
