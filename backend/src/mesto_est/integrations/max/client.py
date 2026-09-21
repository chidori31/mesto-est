import asyncio
import ssl
import time
from pathlib import Path

import httpx
from pydantic import SecretStr

from mesto_est.logging import log_event

API_URL = "https://platform-api2.max.ru"


class MaxApiError(Exception):
    """Safe classification only: never retain upstream text, URL, headers or token."""

    def __init__(self, code: str, *, retryable=False, status=None):
        super().__init__(code)
        self.code, self.retryable, self.status = code, retryable, status


class RequestLimiter:
    """Conservative one-instance ceiling: all methods together below 2 requests/s."""

    def __init__(self):
        self._lock = asyncio.Lock()
        self._next = 0.0

    async def acquire(self):
        async with self._lock:
            delay = self._next - time.monotonic()
            if delay > 0:
                await asyncio.sleep(delay)
            self._next = time.monotonic() + 0.55


def tls_context(ca_file: Path | None = None) -> ssl.SSLContext:
    context = ssl.create_default_context()
    if ca_file is not None:
        context.load_verify_locations(cafile=str(ca_file))
    return context


class MaxBotClient:
    def __init__(self, token: SecretStr, *, ca_file=None, transport=None, limiter=None):
        self._http = httpx.AsyncClient(
            base_url=API_URL,
            headers={"Authorization": token.get_secret_value()},
            verify=tls_context(ca_file),
            timeout=httpx.Timeout(10, connect=3),
            follow_redirects=False,
            trust_env=False,
            transport=transport,
        )
        self._limiter = limiter or RequestLimiter()

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        await self._http.aclose()

    async def _post(self, path, *, params, body):
        await self._limiter.acquire()
        try:
            async with asyncio.timeout(10):
                response = await self._http.post(path, params=params, json=body)
        except (httpx.TransportError, TimeoutError):
            log_event("max_request_result", outcome="RETRYABLE")
            raise MaxApiError("MAX_TRANSPORT_ERROR", retryable=True) from None
        log_event(
            "max_request_result",
            status_code=response.status_code,
            outcome=None
            if response.status_code == 200
            else (
                "RETRYABLE"
                if response.status_code == 429 or response.status_code >= 500
                else "PERMANENT"
            ),
        )
        if response.status_code != 200:
            raise MaxApiError(
                "MAX_HTTP_ERROR",
                retryable=response.status_code == 429 or response.status_code >= 500,
                status=response.status_code,
            )
        try:
            data = response.json()
        except ValueError:
            raise MaxApiError("MAX_INVALID_RESPONSE", retryable=True) from None
        if not isinstance(data, dict):
            raise MaxApiError("MAX_INVALID_RESPONSE", retryable=True)
        if data.get("success") is False:
            raise MaxApiError("MAX_REJECTED")
        return data

    async def send(self, user_id: int, card) -> str:
        data = await self._post("/messages", params={"user_id": user_id}, body=card.body())
        try:
            mid = data["message"]["body"]["mid"]
            if not isinstance(mid, str) or not mid:
                raise ValueError
            log_event("max_request_result", action="send", status_code=200, outcome="SUCCESS")
            return mid
        except (KeyError, TypeError, ValueError):
            raise MaxApiError("MAX_INVALID_RESPONSE", retryable=True) from None

    async def answer(self, callback_id: str, card) -> None:
        data = await self._post(
            "/answers", params={"callback_id": callback_id}, body={"message": card.body()}
        )
        if data.get("success") is not True:
            raise MaxApiError("MAX_INVALID_RESPONSE", retryable=True)
        log_event("max_request_result", action="answer", status_code=200, outcome="SUCCESS")
