from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from pydantic import ValidationError

from mesto_est.settings import Settings


def test_optional_max_settings_and_secrets_are_safe():
    settings = Settings(
        _env_file=None,
        database_url="postgresql://test@localhost/test",
        max_bot_token="token-canary",
        max_webhook_secret="s" * 32,
        max_ca_bundle="",
    )
    assert settings.max_ca_bundle is None
    assert "token-canary" not in repr(settings)
    assert "s" * 32 not in repr(settings)
    with pytest.raises(ValidationError) as error:
        Settings(
            _env_file=None,
            database_url="postgresql://test@localhost/test",
            max_webhook_secret="unsafe-secret-canary!",
        )
    assert "unsafe-secret-canary" not in str(error.value)


def test_cli_without_token_fails_safely_before_opening_database(monkeypatch, capsys):
    from mesto_est.integrations.max import cli

    monkeypatch.setenv("DATABASE_URL", "postgresql://test@localhost/test")
    monkeypatch.setenv("MAX_BOT_TOKEN", "")
    monkeypatch.setattr(cli, "configure_logging", lambda level: None)
    monkeypatch.setattr(cli, "Database", lambda *args: pytest.fail("must not connect"))
    assert cli.main(["process-inbox", str(uuid4())]) == 1
    assert "Traceback" not in capsys.readouterr().err


async def test_cli_dispatches_exactly_one_record_and_closes_resources(monkeypatch):
    from mesto_est.integrations.max import cli

    record_id = uuid4()
    db = type("DB", (), {"close": AsyncMock()})()
    transport = AsyncMock()
    client = AsyncMock()
    client.__aenter__.return_value = transport
    adapter = type("Adapter", (), {"process_one": AsyncMock(), "deliver_one": AsyncMock()})()
    monkeypatch.setattr(cli, "Database", lambda settings: db)
    monkeypatch.setattr(cli, "MaxBotClient", lambda *args, **kwargs: client)
    monkeypatch.setattr(cli, "Worker", lambda *args, **kwargs: adapter)
    settings = Settings(
        _env_file=None, database_url="postgresql://test@localhost/test", max_bot_token="fake-token"
    )
    await cli.run_once(settings, "process-inbox", record_id)
    adapter.process_one.assert_awaited_once_with(record_id=record_id)
    adapter.deliver_one.assert_not_awaited()
    db.close.assert_awaited_once()
    client.__aexit__.assert_awaited_once()


@pytest.mark.parametrize("callback_id", [None, "", "   "])
def test_callback_requires_nonempty_identifier(callback_id):
    from mesto_est.integrations.max.schemas import InvalidUpdate, parse_update

    with pytest.raises(InvalidUpdate):
        parse_update(
            {
                "update_type": "message_callback",
                "timestamp": 1,
                "callback": {"user": {"user_id": 1}, "callback_id": callback_id},
            }
        )


def test_recurring_sessions_are_distinguishable_and_list_fits_max_limit():
    from datetime import UTC, datetime, timedelta

    from mesto_est.integrations.max.presentation import render, render_list
    from mesto_est.participation.views import ParticipationView

    views = [
        ParticipationView(
            session_id=uuid4(),
            resource_id=uuid4(),
            title="Йога" * 50,
            venue="Площадка" * 25,
            starts_at=datetime(2026, 10, 1, tzinfo=UTC) + timedelta(days=i),
            timezone="Europe/Moscow",
            state="BOOKING_CONFIRMED",
            can_cancel=True,
        )
        for i in range(10)
    ]
    card = render_list(views)
    assert len(card.body()["text"]) <= 4000
    assert "01.10.2026 03:00" in card.text and "10.10.2026 03:00" in card.text
    assert len({row[0].text for row in card.buttons}) == 10
    assert "01.10.2026 03:00" in render(views[0]).text
    assert views[0].venue in render(views[0]).text
