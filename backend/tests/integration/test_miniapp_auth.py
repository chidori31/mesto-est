import time

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import func, select

from mesto_est.main import create_app
from mesto_est.models import MaxUser
from mesto_est.settings import Settings
from tests.security.test_init_data import TOKEN, signed


@pytest.mark.parametrize("case", ["tampered", "expired", "duplicate", "both", "unsigned"])
async def test_invalid_auth_does_not_create_user(world, settings, case):
    app = create_app(settings)
    app.state.database = world.db
    app.state.settings = settings.model_copy(update={"max_bot_token": SecretStr(TOKEN)})
    data = signed(
        {
            "auth_date": str(int(time.time()) - (3601 if case == "expired" else 0)),
            "user": '{"id":99}',
        }
    )
    headers = [("X-Max-Init-Data", data.replace("99", "98") if case == "tampered" else data)]
    if case == "duplicate":
        headers *= 2
    if case == "both":
        headers.append(("X-Dev-Auth", "x"))
    if case == "unsigned":
        headers = []
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/api/me/bookings", headers=headers)
        assert response.status_code == 401
        assert "hash" not in response.text
    async with world.db.transaction() as tx:
        assert await tx.scalar(select(func.count()).select_from(MaxUser)) == 4


@pytest.mark.parametrize("case", ["valid", "remote", "forwarded", "origin", "host", "secret"])
async def test_dev_auth_is_local_fixed_identity(world, settings, case):
    config = Settings(
        _env_file=None,
        database_url=settings.database_url,
        app_env="development",
        dev_auth_enabled=True,
        dev_auth_secret="d" * 32,
        dev_max_user_id=1,
    )
    app = create_app(config)
    app.state.settings = config
    app.state.database = world.db
    headers = {"X-Dev-Auth": "x" * 32 if case == "secret" else "d" * 32}
    if case == "forwarded":
        headers["X-Forwarded-For"] = "127.0.0.1"
    if case == "origin":
        headers["Origin"] = "https://attacker.example"
    transport = httpx.ASGITransport(
        app=app, client=("203.0.113.1" if case == "remote" else "127.0.0.1", 123)
    )
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://evil.example" if case == "host" else "http://127.0.0.1",
    ) as client:
        response = await client.get("/api/me/bookings?user_id=2", headers=headers)
        assert response.status_code == (200 if case == "valid" else 401)
        if case == "valid":
            assert response.json()["auth_mode"] == "dev"
