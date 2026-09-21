from uuid import UUID, uuid4

import httpx
import pytest
from domain_helpers import change, invariants, rows

from mesto_est.main import create_app
from mesto_est.models import Booking, Offer, WaitlistEntry

pytestmark = pytest.mark.integration


@pytest.fixture
async def api(world, settings):
    app = create_app(settings)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            yield app, client


def as_actor(app, world, user):
    from mesto_est.auth.actor import Actor
    from mesto_est.auth.dependencies import get_actor

    app.dependency_overrides[get_actor] = lambda: Actor(world.users[user])


async def command(client, method, path, *, key=None, **kwargs):
    return await client.request(
        method, path, headers={"Idempotency-Key": str(key or uuid4())}, **kwargs
    )


async def make_offer(api, world):
    app, client = api
    as_actor(app, world, 0)
    booking = await command(client, "POST", f"/api/sessions/{world.session_id}/bookings")
    assert booking.status_code == 201
    as_actor(app, world, 1)
    entry = await command(client, "POST", f"/api/sessions/{world.session_id}/waitlist")
    assert entry.status_code == 201
    as_actor(app, world, 0)
    cancelled = await command(
        client, "POST", f"/api/bookings/{booking.json()['resource_id']}/cancel"
    )
    assert cancelled.status_code == 200
    return (await rows(world, Offer))[0]


@pytest.mark.parametrize(
    "method,path",
    [
        ("POST", "/api/sessions/{id}/bookings"),
        ("POST", "/api/sessions/{id}/waitlist"),
        ("DELETE", "/api/waitlist/{id}"),
        ("POST", "/api/bookings/{id}/cancel"),
        ("POST", "/api/offers/{id}/accept"),
        ("POST", "/api/offers/{id}/decline"),
        ("POST", "/api/admin/sessions/{id}/cancel"),
    ],
)
async def test_mutations_fail_closed_without_authenticated_actor(api, world, method, path):
    _, client = api
    response = await command(
        client,
        method,
        path.format(id=world.session_id),
        json={"user_id": str(world.users[0])},
    )
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "AUTHENTICATION_REQUIRED"
    assert not await rows(world, Booking)
    assert not await rows(world, WaitlistEntry)


async def test_http_uuid_inputs_and_required_idempotency_key(api, world):
    app, client = api
    as_actor(app, world, 0)
    path = f"/api/sessions/{world.session_id}/waitlist"
    missing = await client.post(path)
    malformed = await client.post(path, headers={"Idempotency-Key": "invalid-key"})
    bad_id = await command(client, "POST", "/api/sessions/not-a-uuid/waitlist")
    for response in (missing, malformed, bad_id):
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "INVALID_REQUEST"
        assert response.json()["request_id"] == response.headers["x-request-id"]
    assert not await rows(world, WaitlistEntry)


async def test_http_join_replay_leave_and_conflicting_key(api, world):
    app, client = api
    as_actor(app, world, 0)
    booked = await command(client, "POST", f"/api/sessions/{world.session_id}/bookings")
    assert booked.status_code == 201 and booked.json()["status"] == "CONFIRMED"
    as_actor(app, world, 1)
    key = uuid4()
    path = f"/api/sessions/{world.session_id}/waitlist"
    joined = await command(client, "POST", path, key=key)
    assert joined.status_code == 201 and joined.json()["status"] == "WAITING"
    entry_id = joined.json()["resource_id"]
    replay = await command(client, "POST", path, key=key)
    assert replay.status_code == 200 and replay.json()["resource_id"] == entry_id
    duplicate = await command(client, "POST", path)
    assert duplicate.status_code == 200 and duplicate.json()["resource_id"] == entry_id
    left = await command(client, "DELETE", f"/api/waitlist/{entry_id}")
    assert left.status_code == 200 and left.json()["status"] == "LEFT"
    terminal = await command(client, "POST", path, key=key)
    assert terminal.status_code == 200 and terminal.json()["status"] == "LEFT"
    conflict = await command(client, "POST", f"/api/sessions/{world.session_id}/bookings", key=key)
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"
    assert len(await rows(world, WaitlistEntry)) == 1
    await invariants(world)


async def test_http_accept_hides_wrong_owner_and_replay_does_not_duplicate(api, world):
    app, client = api
    offer = await make_offer(api, world)
    path = f"/api/offers/{offer.id}/accept"
    as_actor(app, world, 2)
    wrong = await command(client, "POST", path, json={"user_id": str(world.users[1])})
    assert wrong.status_code == 404 and wrong.json()["error"]["code"] == "NOT_FOUND"
    as_actor(app, world, 1)
    key = uuid4()
    accepted = await command(client, "POST", path, key=key)
    assert accepted.status_code == 200 and accepted.json()["status"] == "CONFIRMED"
    repeated = await command(client, "POST", path, key=key)
    assert repeated.status_code == 200
    assert repeated.json()["resource_id"] == accepted.json()["resource_id"]
    assert len(await rows(world, Booking)) == 2
    entry = (await rows(world, WaitlistEntry))[0]
    assert entry.status == "FULFILLED"
    assert (await rows(world, Offer))[0].status == "ACCEPTED"
    assert entry.user_id == world.users[1]
    UUID(accepted.headers["x-request-id"])
    await invariants(world)


async def test_http_decline_leaves_queue_and_rejects_late_accept(api, world):
    app, client = api
    offer = await make_offer(api, world)
    as_actor(app, world, 1)
    declined = await command(client, "POST", f"/api/offers/{offer.id}/decline")
    assert declined.status_code == 200 and declined.json()["status"] == "DECLINED"
    assert (await rows(world, WaitlistEntry))[0].status == "LEFT"
    rejected = await command(client, "POST", f"/api/offers/{offer.id}/accept")
    assert rejected.status_code == 409
    assert rejected.json()["error"]["code"] == "OFFER_NOT_ACTIVE"
    assert not any(b.status == "CONFIRMED" for b in await rows(world, Booking))
    await invariants(world)


async def test_http_expiration_conflict_commits_domain_expiration(api, world):
    app, client = api
    offer = await make_offer(api, world)
    await change(
        world,
        "UPDATE offer SET created_at=now()-interval '2 hours', "
        "expires_at=now()-interval '1 hour' WHERE id=:id",
        id=offer.id,
    )
    as_actor(app, world, 1)
    response = await command(client, "POST", f"/api/offers/{offer.id}/accept")
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "OFFER_EXPIRED"
    assert (await rows(world, Offer))[0].status == "EXPIRED"
    assert (await rows(world, WaitlistEntry))[0].status == "LEFT"
    assert not any(b.status == "CONFIRMED" for b in await rows(world, Booking))
    await invariants(world)


async def test_http_session_cancel_requires_membership_and_cancels_pending_offer(api, world):
    app, client = api
    offer = await make_offer(api, world)
    path = f"/api/admin/sessions/{world.session_id}/cancel"
    as_actor(app, world, 1)
    denied = await command(client, "POST", path)
    assert denied.status_code == 403
    assert (await rows(world, Offer))[0].status == "ACTIVE"
    as_actor(app, world, 3)
    cancelled = await command(client, "POST", path)
    assert cancelled.status_code == 200 and cancelled.json()["status"] == "CANCELLED"
    assert (await rows(world, Offer))[0].status == "CANCELLED"
    assert (await rows(world, WaitlistEntry))[0].status == "LEFT"
    as_actor(app, world, 1)
    rejected = await command(client, "POST", f"/api/offers/{offer.id}/accept")
    assert rejected.status_code == 409
    await invariants(world)
