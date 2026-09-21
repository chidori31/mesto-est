import os
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_ROOT.parent / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
        frozen=True,
    )

    database_url: SecretStr
    app_env: Literal["production", "development"] = "production"
    demo_mode: bool = False
    dev_auth_enabled: bool = False
    dev_auth_secret: SecretStr | None = None
    dev_max_user_id: int | None = Field(default=None, gt=0, lt=2**63)
    max_bot_username: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_]{1,64}$")
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    db_connect_timeout_seconds: float = Field(default=3, gt=0, le=30)
    db_pool_timeout_seconds: float = Field(default=2, gt=0, le=30)
    db_statement_timeout_ms: int = Field(default=5000, gt=0, le=60000)
    readiness_timeout_seconds: float = Field(default=5, gt=0, le=30)
    offer_ttl_seconds: int = Field(default=1200, ge=1, le=86400)
    max_bot_token: SecretStr | None = None
    max_webhook_secret: SecretStr | None = None
    max_ca_bundle: Path | None = None
    worker_max_attempts: int = Field(default=8, ge=1, le=32)
    worker_lease_seconds: int = Field(default=60, ge=10, le=600)
    worker_delivery_timeout_seconds: float = Field(default=20, gt=0, le=60)
    worker_batch_size: int = Field(default=20, ge=1, le=100)
    worker_tick_seconds: float = Field(default=1, ge=0.1, le=60)
    host: str = "127.0.0.1"
    port: int = Field(default=8000, ge=1, le=65535)

    @model_validator(mode="after")
    def demo_guard(self):
        if self.demo_mode:
            url = make_url(self.database_url.get_secret_value())
            if (
                self.app_env != "development"
                or url.host not in {"127.0.0.1", "::1", "localhost", "postgres"}
                or bool(url.query)
                or not url.database.endswith(("_demo", "_test"))
                or self.max_bot_token is not None
                or self.max_webhook_secret is not None
                or any(os.getenv(n) for n in ("RAILWAY_ENVIRONMENT", "RAILWAY_SERVICE_ID"))
            ):
                raise ValueError("DEMO requires an isolated offline development database")
        return self

    @model_validator(mode="after")
    def worker_budget(self):
        if self.worker_lease_seconds <= self.worker_delivery_timeout_seconds + 5:
            raise ValueError("Worker lease must exceed delivery timeout plus 5 seconds")
        return self

    @model_validator(mode="after")
    def dev_auth_guard(self):
        if self.dev_auth_enabled:
            url = make_url(self.database_url.get_secret_value())
            if (
                self.app_env != "development"
                or self.host not in {"127.0.0.1", "::1", "localhost"}
                or url.host not in {"127.0.0.1", "::1", "localhost"}
                or bool(url.query)
                or not url.database.endswith(("_dev", "_test"))
                or self.max_bot_token is not None
                or self.dev_max_user_id is None
                or self.dev_auth_secret is None
                or len(self.dev_auth_secret.get_secret_value()) < 32
                or any(os.getenv(name) for name in ("RAILWAY_ENVIRONMENT", "RAILWAY_SERVICE_ID"))
            ):
                raise ValueError("DEV auth requires isolated local development configuration")
        return self

    @field_validator(
        "max_bot_token",
        "max_webhook_secret",
        "max_ca_bundle",
        "max_bot_username",
        "dev_auth_secret",
        "dev_max_user_id",
        mode="before",
    )
    @classmethod
    def empty_max_setting(cls, value):
        return None if value == "" else value

    @field_validator("max_webhook_secret")
    @classmethod
    def validate_webhook_secret(cls, value):
        import re

        if value is not None and not re.fullmatch(
            r"[A-Za-z0-9_-]{32,256}", value.get_secret_value()
        ):
            raise ValueError("MAX_WEBHOOK_SECRET must have 32-256 URL-safe characters")
        return value

    @field_validator("database_url")
    @classmethod
    def postgres_only(cls, value: SecretStr) -> SecretStr:
        try:
            url = make_url(value.get_secret_value())
            if url.drivername not in {"postgres", "postgresql", "postgresql+asyncpg"}:
                raise ValueError
            if not url.host or not url.database or not url.username:
                raise ValueError
            if url.port is not None and not 1 <= url.port <= 65535:
                raise ValueError
            normalized = url.set(drivername="postgresql+asyncpg")
        except (ArgumentError, ValueError, TypeError):
            raise ValueError(
                "DATABASE_URL must be a PostgreSQL URL with user, host and database"
            ) from None
        return SecretStr(normalized.render_as_string(hide_password=False))
