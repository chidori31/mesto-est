import pytest
from pydantic import ValidationError

from mesto_est.settings import Settings


@pytest.mark.parametrize(
    "overrides",
    [
        {"app_env": "production"},
        {"max_bot_token": "never-send-real-messages"},
        {"max_webhook_secret": "x" * 32},
        {"database_url": "postgresql://u:p@remote.example/mesto_demo"},
        {"database_url": "postgresql://u:p@localhost/real"},
    ],
)
def test_demo_rejects_unsafe_configuration(overrides):
    values = dict(
        database_url="postgresql://u:p@postgres/mesto_demo",
        app_env="development",
        demo_mode=True,
        _env_file=None,
    )
    values.update(overrides)
    with pytest.raises(ValidationError):
        Settings(**values)


def test_demo_allows_isolated_compose():
    assert Settings(
        database_url="postgresql://u:p@postgres/mesto_demo",
        app_env="development",
        demo_mode=True,
        _env_file=None,
    ).demo_mode


def test_demo_rejects_railway_environment(monkeypatch):
    monkeypatch.setenv("RAILWAY_SERVICE_ID", "example")
    with pytest.raises(ValidationError):
        Settings(
            database_url="postgresql://u:p@postgres/mesto_demo",
            app_env="development",
            demo_mode=True,
            _env_file=None,
        )
