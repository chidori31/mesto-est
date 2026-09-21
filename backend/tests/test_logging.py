import json
import logging
import os
import subprocess
import sys
from uuid import uuid4

from mesto_est.logging import JsonFormatter, bind_log_context, log_context, logging_scope


def test_library_messages_and_tracebacks_are_not_logged():
    record = logging.LogRecord(
        "sqlalchemy.engine", logging.ERROR, "", 1, "SELECT secret-log-canary", (), None
    )
    try:
        raise RuntimeError("exception-log-canary")
    except RuntimeError:
        record.exc_info = sys.exc_info()
    formatted = JsonFormatter().format(record)
    assert json.loads(formatted)["event"] == "library_log"
    assert "canary" not in formatted


def test_bad_config_cli_fails_without_traceback_or_secret():
    env = {**os.environ, "DATABASE_URL": "invalid-cli-secret-canary"}
    result = subprocess.run(
        [sys.executable, "-m", "mesto_est"], env=env, capture_output=True, text=True, timeout=10
    )
    assert result.returncode == 1
    assert json.loads(result.stdout)["event"] == "configuration_invalid"
    assert "canary" not in result.stdout + result.stderr
    assert "Traceback" not in result.stdout + result.stderr


def test_internal_identifiers_and_controlled_results_are_observable():
    identity = uuid4()
    record = logging.LogRecord("mesto_est", logging.INFO, "", 1, "", (), None)
    record.event = "request_completed"
    record.session_id = identity
    record.booking_id = identity
    record.action = "accept_offer"
    record.outcome = "COMMITTED"
    record.attempts = 2
    record.token = "private-pass-canary"
    record.error = "private-SQL-canary"
    payload = json.loads(JsonFormatter().format(record))
    assert payload["session_id"] == str(identity)
    assert payload["booking_id"] == str(identity)
    assert payload["action"] == "accept_offer"
    assert payload["outcome"] == "COMMITTED"
    assert payload["attempts"] == 2
    assert "canary" not in json.dumps(payload)


def test_untyped_or_uncontrolled_log_values_are_discarded():
    record = logging.LogRecord("mesto_est", logging.INFO, "", 1, "", (), None)
    record.event = "request_completed"
    record.session_id = "private-token-canary"
    record.action = "private-body-canary"
    record.outcome = "private-error-canary"
    record.attempts = "private-value-canary"
    assert "canary" not in JsonFormatter().format(record)


def test_worker_log_scope_does_not_leak_previous_delivery_metadata():
    baseline = log_context.set(None)
    try:
        with logging_scope(outbox_id=uuid4()):
            bind_log_context(correlation_id=uuid4(), session_id=uuid4())
        assert log_context.get() is None
        with logging_scope(outbox_id=uuid4()):
            assert "correlation_id" not in log_context.get()
            assert "session_id" not in log_context.get()
    finally:
        log_context.reset(baseline)
