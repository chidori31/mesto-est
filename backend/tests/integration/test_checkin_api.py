from uuid import UUID

import httpx
from domain_helpers import invoke, rows

from mesto_est.auth.actor import Actor
from mesto_est.auth.dependencies import get_actor
from mesto_est.main import create_app
from mesto_est.models import AuditLog, Pass


async def test_owner_credentials_and_coordinator_manual_api(world, settings):
    booked = await invoke(world, "book_session")
    app = create_app(settings)
    app.state.database = world.db
    app.dependency_overrides[get_actor] = lambda: Actor(world.users[0])
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get(f"/api/me/bookings/{booked.resource_id}/pass")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "VALID" and len(data["token"]) == 32
        assert data["booking"]["title"] == "Class"
        assert response.headers["cache-control"] == "no-store"
        app.dependency_overrides[get_actor] = lambda: Actor(world.users[1])
        assert (await client.get(f"/api/me/bookings/{booked.resource_id}/pass")).status_code == 404
        app.dependency_overrides[get_actor] = lambda: Actor(world.users[3])
        context = await client.get(f"/api/check-in/sessions/{world.session_id}")
        assert context.status_code == 200 and context.json()["id"] == str(world.session_id)
        path = f"/api/check-in/sessions/{world.session_id}"
        first = await client.post(path, json={"short_code": data["short_code"]})
        repeated = await client.post(path, json={"token": data["token"]})
        assert first.status_code == 201 and repeated.status_code == 200
        assert first.json()["check_in"] == repeated.json()["check_in"]
        audit = next(a for a in await rows(world, AuditLog) if a.event_type == "checked_in")
        assert audit.correlation_id == UUID(first.headers["X-Request-ID"])
        assert data["token"] not in first.text and data["short_code"] not in first.text
        for body in (
            {},
            {"token": data["token"], "short_code": data["short_code"]},
            {"token": "bad"},
        ):
            assert (await client.post(path, json=body)).status_code == 422
        app.dependency_overrides[get_actor] = lambda: Actor(world.users[0])
        used = (await client.get(f"/api/me/bookings/{booked.resource_id}/pass")).json()
        assert used["status"] == "USED" and used["token"] is None and used["short_code"] is None


async def test_checkin_api_limits_attempts_without_logging_credentials(world, settings, caplog):
    await invoke(world, "book_session")
    credential = (await rows(world, Pass))[0]
    app = create_app(settings)
    app.state.database = world.db
    app.dependency_overrides[get_actor] = lambda: Actor(world.users[3])
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        for _ in range(30):
            response = await client.post(
                f"/api/check-in/sessions/{world.session_id}", json={"token": "0" * 32}
            )
            assert response.status_code == 404
        response = await client.post(
            f"/api/check-in/sessions/{world.session_id}", json={"token": credential.token}
        )
        assert response.status_code == 429
        assert credential.token not in caplog.text and credential.short_code not in caplog.text
