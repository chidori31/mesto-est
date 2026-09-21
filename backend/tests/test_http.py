import json
import time
from uuid import UUID

import pytest
from fastapi.testclient import TestClient


def make_app():
    from mesto_est.main import create_app
    from mesto_est.settings import Settings

    # A closed local port: health must work even when PostgreSQL is unavailable.
    return create_app(
        Settings(
            database_url="postgresql://u:db-secret-canary@127.0.0.1:1/test",
            db_connect_timeout_seconds=1,
            readiness_timeout_seconds=1,
            _env_file=None,
        )
    )


def test_health_without_database():
    with TestClient(make_app()) as client:
        result = client.get("/health")
    assert result.status_code == 200
    assert result.json() == {"status": "ok"}
    UUID(result.headers["x-request-id"])


def test_readiness_database_unavailable_is_safe(capsys):
    with TestClient(make_app()) as client:
        result = client.get("/ready")
    assert result.status_code == 503
    assert result.json()["error"]["code"] == "NOT_READY"
    assert result.json()["request_id"] == result.headers["x-request-id"]
    assert "db-secret-canary" not in result.text + capsys.readouterr().out


def test_unhandled_exception_is_sanitized_and_correlated(capsys):
    app = make_app()

    @app.get("/test-error")
    async def broken():
        raise RuntimeError("postgresql://u:exception-secret-canary@host/db SELECT secret")

    with TestClient(app, raise_server_exceptions=False) as client:
        result = client.get(
            "/test-error?token=query-secret-canary",
            headers={
                "Authorization": "Bearer auth-secret-canary",
                "X-Request-ID": "untrusted-secret-canary",
            },
        )
    assert result.status_code == 500
    assert result.json()["error"]["code"] == "INTERNAL_ERROR"
    assert result.json()["request_id"] == result.headers["x-request-id"]
    log = capsys.readouterr().out
    for secret in [
        "exception-secret-canary",
        "query-secret-canary",
        "auth-secret-canary",
        "untrusted-secret-canary",
    ]:
        assert secret not in log + result.text
    records = [json.loads(line) for line in log.splitlines() if line]
    assert records
    assert all({"timestamp", "level", "request_id", "event"} <= r.keys() for r in records)
    assert any(
        r["event"] == "request_failed" and r["request_id"] == result.headers["x-request-id"]
        for r in records
    )


def test_validation_and_not_found_do_not_echo_input():
    app = make_app()

    @app.get("/test-validation")
    async def validated(count: int):
        return {"count": count}

    with TestClient(app) as client:
        invalid = client.get("/test-validation?count=validation-secret-canary")
        missing = client.get("/missing-secret-canary")
    assert invalid.status_code == 422
    assert invalid.json()["error"]["code"] == "INVALID_REQUEST"
    assert "validation-secret-canary" not in invalid.text
    assert missing.status_code == 404
    assert "missing-secret-canary" not in missing.text


def test_authenticated_api_connection_refusal_returns_safe_503(capsys):
    from mesto_est.main import create_app
    from mesto_est.settings import Settings
    from tests.security.test_init_data import TOKEN, signed

    app = create_app(
        Settings(
            _env_file=None,
            database_url="postgresql://u:db-refusal-canary@127.0.0.1:1/test",
            max_bot_token=TOKEN,
            db_connect_timeout_seconds=1,
        )
    )
    auth = signed({"auth_date": str(int(time.time())), "user": '{"id":1}'})
    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/api/me/bookings", headers={"X-Max-Init-Data": auth})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "BACKEND_UNAVAILABLE"
    assert response.json()["request_id"] == response.headers["x-request-id"]
    assert "db-refusal-canary" not in response.text + capsys.readouterr().out


@pytest.mark.parametrize("failure", [TimeoutError, OSError])
def test_backend_transport_failure_has_retryable_safe_response(failure, capsys):
    app = make_app()

    @app.get("/test-transport")
    async def broken():
        raise failure("transport-private-canary")

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/test-transport")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "BACKEND_UNAVAILABLE"
    assert "transport-private-canary" not in response.text + capsys.readouterr().out
