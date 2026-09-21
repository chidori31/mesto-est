from datetime import timedelta
from uuid import UUID, uuid4

import httpx
import pytest
from domain_helpers import invoke, rows

from mesto_est.auth.actor import Actor
from mesto_est.auth.dependencies import get_actor
from mesto_est.main import create_app
from mesto_est.models import AuditLog, Booking, EventSession, OrganizerMembership, Pass


@pytest.fixture
async def admin(world, settings):
    app = create_app(settings)
    app.state.database = world.db
    app.state.settings = settings
    app.dependency_overrides[get_actor] = lambda: Actor(world.users[3])
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as c:
        yield c, app


async def test_coordinator_create_publish_retry_counts_and_cancel(world, admin):
    c, app = admin
    organizations = (await c.get("/api/admin/organizations")).json()
    assert organizations["items"][0]["id"] == str(world.org_id)
    venue = (await c.get(f"/api/admin/organizations/{world.org_id}/venues")).json()["items"][0]
    event = (await rows(world, EventSession))[0]
    identifier = uuid4()
    data = dict(
        id=str(identifier),
        venue_id=venue["id"],
        title="Новое занятие",
        capacity=2,
        starts_at=(event.starts_at + timedelta(days=1)).isoformat(),
        ends_at=(event.ends_at + timedelta(days=1)).isoformat(),
        instructions="Вход справа",
        waitlist_enabled=True,
    )
    path = f"/api/admin/organizations/{world.org_id}/sessions"
    created = await c.post(path, json=data)
    assert created.status_code == 201
    audit = next(a for a in await rows(world, AuditLog) if a.aggregate_id == identifier)
    assert audit.correlation_id == UUID(created.headers["X-Request-ID"])
    assert (await c.post(path, json=data)).status_code == 200
    assert len(await rows(world, EventSession)) == 2
    assert (await c.post(path, json={**data, "capacity": 3})).status_code == 409
    publish = f"/api/admin/sessions/{identifier}/publish"
    assert (await c.post(publish)).json()["status"] == "OPEN"
    assert (await c.post(publish)).status_code == 200
    booked = await invoke(world, "book_session", target=identifier)
    detail = (await c.get(f"/api/admin/sessions/{identifier}")).json()
    assert detail["confirmed"] == 1 and detail["capacity"] == 2 and detail["checked_in"] == 0
    people = (await c.get(f"/api/admin/sessions/{identifier}/participants")).json()
    assert people["items"][0]["booking_status"] == "CONFIRMED"
    assert not {"max_user_id", "user_id", "token", "short_code", "first_name"} & set(
        people["items"][0]
    )
    cancel = await c.post(
        f"/api/admin/sessions/{identifier}/cancel", headers={"Idempotency-Key": str(uuid4())}
    )
    assert cancel.status_code == 200
    assert (
        next(b for b in await rows(world, Booking) if b.id == booked.resource_id).status
        == "CANCELLED"
    )
    assert (await rows(world, Pass))[0].revoked_at


@pytest.mark.parametrize("identity", [0, 1])
async def test_ordinary_user_cannot_read_or_mutate_admin(world, admin, identity):
    c, app = admin
    app.dependency_overrides[get_actor] = lambda: Actor(world.users[identity])
    assert (await c.get("/api/admin/organizations")).json()["items"] == []
    for path in [
        f"/api/admin/organizations/{world.org_id}/sessions",
        f"/api/admin/organizations/{world.org_id}/venues",
        f"/api/admin/sessions/{world.session_id}",
        f"/api/admin/sessions/{world.session_id}/participants",
        f"/api/check-in/sessions/{world.session_id}",
    ]:
        assert (await c.get(path)).status_code == 403
    assert (await c.post(f"/api/admin/sessions/{world.session_id}/publish")).status_code == 403
    assert (
        await c.post(
            f"/api/admin/sessions/{world.session_id}/cancel",
            headers={"Idempotency-Key": str(uuid4())},
        )
    ).status_code == 403


async def test_revoked_membership_is_checked_each_request(world, admin):
    c, _ = admin
    assert (await c.get(f"/api/admin/sessions/{world.session_id}")).status_code == 200
    async with world.db.transaction() as tx:
        member = await tx.get(OrganizerMembership, (await rows(world, OrganizerMembership))[0].id)
        member.active = False
    assert (await c.get(f"/api/admin/sessions/{world.session_id}")).status_code == 403


async def test_forged_org_body_is_rejected(world, admin):
    c, _ = admin
    event = (await rows(world, EventSession))[0]
    payload = dict(
        id=str(uuid4()),
        venue_id=str(event.venue_id),
        organization_id=str(world.org_id),
        title="X",
        capacity=1,
        starts_at=event.starts_at.isoformat(),
        ends_at=event.ends_at.isoformat(),
    )
    assert (
        await c.post(f"/api/admin/organizations/{world.org_id}/sessions", json=payload)
    ).status_code == 422


async def test_foreign_org_venue_and_checkin_rejected(world, admin):
    from mesto_est.models import CheckIn, Organization, Venue

    c, _ = admin
    own = (await rows(world, EventSession))[0]
    async with world.db.transaction() as tx:
        org = Organization(name="Foreign")
        tx.add(org)
        await tx.flush()
        venue = Venue(organization_id=org.id, name="Private", address="Hidden")
        tx.add(venue)
        await tx.flush()
        event = EventSession(
            organization_id=org.id,
            venue_id=venue.id,
            title="Foreign",
            capacity=1,
            starts_at=own.starts_at,
            ends_at=own.ends_at,
            status="OPEN",
        )
        tx.add(event)
        await tx.flush()
        foreign_org, foreign_venue, foreign_session = org.id, venue.id, event.id
    for path in [
        f"/api/admin/organizations/{foreign_org}/sessions",
        f"/api/admin/organizations/{foreign_org}/venues",
        f"/api/admin/sessions/{foreign_session}",
        f"/api/admin/sessions/{foreign_session}/participants",
    ]:
        assert (await c.get(path)).status_code == 403
    for action in ["publish", "cancel"]:
        assert (
            await c.post(
                f"/api/admin/sessions/{foreign_session}/{action}",
                headers={"Idempotency-Key": str(uuid4())},
            )
        ).status_code == 403
    payload = dict(
        id=str(uuid4()),
        venue_id=str(foreign_venue),
        title="Forged",
        capacity=1,
        starts_at=own.starts_at.isoformat(),
        ends_at=own.ends_at.isoformat(),
    )
    assert (
        await c.post(f"/api/admin/organizations/{world.org_id}/sessions", json=payload)
    ).status_code == 403
    assert (
        await c.post(f"/api/admin/organizations/{foreign_org}/sessions", json=payload)
    ).status_code == 403
    assert (
        await c.post(f"/api/check-in/sessions/{foreign_session}", json={"short_code": "0123456789"})
    ).status_code == 403
    assert not await rows(world, CheckIn)
    assert len(await rows(world, EventSession)) == 2


async def test_actual_statistics_and_anonymous_participants(world, admin):
    from domain_helpers import change, waiting_offer

    from mesto_est.models import Offer

    c, _ = admin
    _, _, offer = await waiting_offer(world)
    await invoke(world, "join_waitlist", user=2)
    path = f"/api/admin/sessions/{world.session_id}"
    d = (await c.get(path)).json()
    assert (d["confirmed"], d["waitlisted"], d["active_offers"]) == (0, 2, 1)
    await change(
        world,
        "UPDATE offer SET created_at=now()-interval '2 minutes', "
        "expires_at=now()-interval '1 second'",
    )
    # Expired-but-unprocessed reservations still count, as in M4/M6.
    assert (await c.get(path)).json()["active_offers"] == 1
    from mesto_est.participation.service import ParticipationService

    await ParticipationService(world.db).expire_offers(world.session_id)
    next_offer = next(o for o in await rows(world, Offer) if o.status == "ACTIVE")
    await invoke(world, "accept_offer", user=2, target=next_offer.id)
    p = next(p for p in await rows(world, Pass) if p.revoked_at is None)
    assert (
        await c.post(
            f"/api/check-in/sessions/{world.session_id}", json={"short_code": p.short_code}
        )
    ).status_code == 201
    d = (await c.get(path)).json()
    assert (
        d["confirmed"],
        d["waitlisted"],
        d["active_offers"],
        d["offers_accepted"],
        d["offers_expired"],
        d["checked_in"],
    ) == (1, 0, 0, 1, 1, 1)
    people = (await c.get(path + "/participants")).json()["items"]
    assert sum(p["checked_at"] is not None for p in people) == 1
    assert all(
        set(p) == {"id", "kind", "booking_status", "waitlist_status", "checked_at", "created_at"}
        for p in people
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("capacity", 0),
        ("capacity", True),
        ("title", " "),
        ("starts_at", "2026-01-01T10:00:00"),
        ("status", "OPEN"),
        ("is_demo", False),
    ],
)
async def test_create_validation(world, admin, field, value):
    c, _ = admin
    event = (await rows(world, EventSession))[0]
    payload = dict(
        id=str(uuid4()),
        venue_id=str(event.venue_id),
        title="X",
        capacity=1,
        starts_at=event.starts_at.isoformat(),
        ends_at=event.ends_at.isoformat(),
    )
    payload[field] = value
    assert (
        await c.post(f"/api/admin/organizations/{world.org_id}/sessions", json=payload)
    ).status_code == 422
    assert len(await rows(world, EventSession)) == 1


async def test_concurrent_create_and_publish_are_idempotent(world, admin):
    import asyncio

    from mesto_est.models import AuditLog

    c, _ = admin
    event = (await rows(world, EventSession))[0]
    identifier = uuid4()
    payload = dict(
        id=str(identifier),
        venue_id=str(event.venue_id),
        title="X",
        capacity=1,
        starts_at=event.starts_at.isoformat(),
        ends_at=event.ends_at.isoformat(),
    )
    path = f"/api/admin/organizations/{world.org_id}/sessions"
    results = await asyncio.gather(c.post(path, json=payload), c.post(path, json=payload))
    assert sorted(r.status_code for r in results) == [200, 201]
    results = await asyncio.gather(
        c.post(f"/api/admin/sessions/{identifier}/publish"),
        c.post(f"/api/admin/sessions/{identifier}/publish"),
    )
    assert [r.status_code for r in results] == [200, 200]
    audit = [a for a in await rows(world, AuditLog) if a.aggregate_id == identifier]
    assert sorted(a.event_type for a in audit) == ["session_created", "session_published"]


async def test_create_denies_ordinary_user_and_past_time(world, admin):
    c, app = admin
    event = (await rows(world, EventSession))[0]
    payload = dict(
        id=str(uuid4()),
        venue_id=str(event.venue_id),
        title="X",
        capacity=1,
        starts_at=event.starts_at.isoformat(),
        ends_at=event.ends_at.isoformat(),
    )
    app.dependency_overrides[get_actor] = lambda: Actor(world.users[0])
    assert (
        await c.post(f"/api/admin/organizations/{world.org_id}/sessions", json=payload)
    ).status_code == 403
    assert (
        await c.post(
            f"/api/check-in/sessions/{world.session_id}", json={"short_code": "0123456789"}
        )
    ).status_code == 403
    app.dependency_overrides[get_actor] = lambda: Actor(world.users[3])
    payload["starts_at"] = "2020-01-01T10:00:00Z"
    payload["ends_at"] = "2020-01-01T11:00:00Z"
    assert (
        await c.post(f"/api/admin/organizations/{world.org_id}/sessions", json=payload)
    ).status_code == 422
    assert len(await rows(world, EventSession)) == 1


async def test_publish_never_revives_cancelled_session(world, admin):
    c, _ = admin
    await invoke(world, "cancel_session", user=3)
    assert (await c.post(f"/api/admin/sessions/{world.session_id}/publish")).status_code == 409
    assert (await rows(world, EventSession))[0].status == "CANCELLED"


async def test_pagination_and_list_counts(world, admin):
    from datetime import UTC, datetime

    from mesto_est.models import MaxUser

    c, _ = admin
    async with world.db.transaction() as tx:
        for i in range(21):
            user = MaxUser(max_user_id=1000 + i)
            tx.add(user)
            await tx.flush()
            tx.add(
                Booking(
                    session_id=world.session_id,
                    user_id=user.id,
                    status="CANCELLED",
                    cancelled_at=datetime.now(UTC),
                )
            )
    path = f"/api/admin/sessions/{world.session_id}/participants"
    first = (await c.get(path)).json()
    second = (await c.get(path + "?offset=20")).json()
    assert len(first["items"]) == 20 and first["has_more"]
    assert len(second["items"]) == 1 and not second["has_more"]
    assert len({p["id"] for p in first["items"] + second["items"]}) == 21
    listed = (await c.get(f"/api/admin/organizations/{world.org_id}/sessions")).json()
    assert listed["items"][0]["confirmed"] == 0
    assert listed["items"][0]["id"] == str(world.session_id)
