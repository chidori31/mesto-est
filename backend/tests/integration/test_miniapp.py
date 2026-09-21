import time
from uuid import uuid4

import httpx
import pytest
from pydantic import SecretStr

from mesto_est.main import create_app
from mesto_est.models import Booking, Pass
from tests.security.test_init_data import TOKEN, signed


@pytest.fixture
async def mini(world, settings):
    app = create_app(settings)
    app.state.settings = settings.model_copy(update={"max_bot_token": SecretStr(TOKEN)})
    app.state.database = world.db
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        client.headers["X-Max-Init-Data"] = signed(
            {"auth_date": str(int(time.time())), "user": '{"id":1}'}
        )
        yield client


async def test_own_bookings_and_pass_credentials_are_owner_only(world, mini):
    async with world.db.transaction() as tx:
        own = Booking(session_id=world.session_id, user_id=world.users[0])
        other = Booking(session_id=world.session_id, user_id=world.users[1])
        tx.add_all([own, other])
        await tx.flush()
        tx.add(Pass(booking_id=own.id, token="a" * 32, short_code="0123456789"))
    response = await mini.get("/api/me/bookings?user_id=" + str(world.users[1]))
    assert response.status_code == 200
    assert [x["id"] for x in response.json()["items"]] == [str(own.id)]
    assert response.headers["cache-control"] == "no-store"
    assert (await mini.get(f"/api/me/bookings/{own.id}")).json()["status"] == "CONFIRMED"
    for route in (
        f"/api/me/bookings/{other.id}",
        f"/api/me/bookings/{other.id}/pass",
        f"/api/me/bookings/{uuid4()}",
    ):
        assert (await mini.get(route)).status_code == 404
    shell = await mini.get(f"/api/me/bookings/{own.id}/pass")
    assert shell.json()["status"] == "VALID"
    assert shell.json()["token"] == "a" * 32 and shell.json()["short_code"] == "0123456789"


async def test_empty_and_unsigned_miniapp(mini):
    assert (await mini.get("/api/me/bookings")).json()["items"] == []
    mini.headers.clear()
    assert (await mini.get("/api/me/bookings?user_id=1")).status_code == 401


@pytest.mark.parametrize("state", ["cancelled", "completed", "revoked", "used", "absent"])
async def test_pass_shell_reflects_persisted_state(world, mini, state):
    from mesto_est.models import CheckIn, EventSession

    async with world.db.transaction() as tx:
        booking = Booking(session_id=world.session_id, user_id=world.users[0])
        tx.add(booking)
        await tx.flush()
        session = await tx.get(EventSession, world.session_id)
        if state in {"cancelled", "completed"}:
            session.status = "CANCELLED" if state == "cancelled" else "COMPLETED"
        if state != "absent":
            credential = Pass(booking_id=booking.id, token="b" * 32, short_code="1123456789")
            tx.add(credential)
            await tx.flush()
            if state == "revoked":
                credential.revoked_at = session.starts_at
            if state == "used":
                tx.add(CheckIn(pass_id=credential.id, checked_by=world.users[3]))
    result = await mini.get(f"/api/me/bookings/{booking.id}/pass")
    assert (
        result.json()["status"]
        == {
            "cancelled": "CLOSED",
            "completed": "CLOSED",
            "revoked": "REVOKED",
            "used": "USED",
            "absent": "NOT_ISSUED",
        }[state]
    )
    detail = (await mini.get(f"/api/me/bookings/{booking.id}")).json()
    assert detail["status"] == {"cancelled": "CANCELLED", "completed": "EXPIRED"}.get(
        state, "CONFIRMED"
    )
