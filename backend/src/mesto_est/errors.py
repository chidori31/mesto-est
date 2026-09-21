import logging
from uuid import UUID, uuid4

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from mesto_est.logging import bind_log_context, log_context, log_event, request_id


def error_response(status: int, code: str) -> JSONResponse:
    return JSONResponse(
        {"error": {"code": code}, "request_id": request_id.get()}, status_code=status
    )


class RequestContextMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        token = request_id.set(str(uuid4()))
        context_token = log_context.set({})
        started = False
        status = 500

        async def send_with_id(message: Message) -> None:
            nonlocal started, status
            if message["type"] == "http.response.start":
                started = True
                status = message["status"]
                message = dict(message)
                message["headers"] = [
                    (k, v) for k, v in message.get("headers", []) if k.lower() != b"x-request-id"
                ] + [(b"x-request-id", request_id.get().encode("ascii"))]
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        except Exception:
            log_event("request_failed", level=logging.ERROR, status_code=500)
            if started:
                # The status cannot be replaced once headers were sent.
                raise
            await error_response(500, "INTERNAL_ERROR")(scope, receive, send_with_id)
        finally:
            route = scope.get("route")
            bind_log_context(action=getattr(route, "name", None))
            for key, value in scope.get("path_params", {}).items():
                if isinstance(value, UUID):
                    bind_log_context(**{key: value})
            log_event("request_completed", status_code=status)
            log_context.reset(context_token)
            request_id.reset(token)
