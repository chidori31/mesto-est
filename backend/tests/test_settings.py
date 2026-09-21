import pytest
from pydantic import ValidationError


def test_settings_load_env_and_mask_database_url(monkeypatch):
    from mesto_est.settings import Settings

    secret = "config-secret-canary"
    monkeypatch.setenv("DATABASE_URL", f"postgresql://user:{secret}@localhost/mesto_test")
    monkeypatch.setenv("PORT", "8123")
    settings = Settings(_env_file=None)
    assert settings.port == 8123
    assert settings.database_url.get_secret_value().startswith("postgresql+asyncpg://")
    assert secret not in repr(settings)


def test_dotenv_loaded_and_environment_overrides(tmp_path, monkeypatch):
    from mesto_est.settings import Settings

    monkeypatch.delenv("DATABASE_URL", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text("DATABASE_URL=postgresql://u:p@localhost/mesto_test\nPORT=8001\n")
    monkeypatch.setenv("PORT", "8002")
    assert Settings(_env_file=env_file).port == 8002


@pytest.mark.parametrize("url", ["", "sqlite:///db.sqlite", "invalid-secret-canary"])
def test_invalid_database_url_fails_without_exposing_input(url):
    from mesto_est.settings import Settings

    with pytest.raises(ValidationError) as exc:
        Settings(database_url=url, _env_file=None)
    assert "invalid-secret-canary" not in str(exc.value)


def test_missing_database_url_is_required(monkeypatch):
    from mesto_est.settings import Settings

    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_bounded_timeouts():
    from mesto_est.settings import Settings

    with pytest.raises(ValidationError):
        Settings(database_url="postgresql://u:p@localhost/test", db_connect_timeout_seconds=0)
