"""Compare real HTTP payloads with published schemas on a real PostgreSQL flow."""

import json
import re
import time
from pathlib import Path
from uuid import uuid4

import httpx
import yaml
from domain_helpers import invariants, rows
from jsonschema import Draft202012Validator, FormatChecker
from pydantic import SecretStr

from mesto_est.main import create_app
from mesto_est.models import Booking, CheckIn, EventSession, Offer, Pass
from tests.security.test_init_data import TOKEN, signed

DATA_API_PATH = Path(__file__).resolve().parents[3] / "DATA-API.yaml"


async def test_published_contract_matches_booking_waitlist_pass_checkin(world, settings):
    app = create_app(settings.model_copy(update={"max_bot_token": SecretStr(TOKEN)}))
    schema = app.openapi()
    sid = str(world.session_id)

    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:

            async def request(method, template, user=1, values=None, **kwargs):
                headers = {
                    "X-Max-Init-Data": signed(
                        {"auth_date": str(int(time.time())), "user": json.dumps({"id": user})}
                    ),
                    "Idempotency-Key": str(uuid4()),
                }
                response = await client.request(
                    method, template.format(**(values or {})), headers=headers, **kwargs
                )
                operation = schema["paths"][template][method.lower()]
                contract = operation["responses"][str(response.status_code)]["content"][
                    "application/json"
                ]["schema"]
                Draft202012Validator(
                    {**contract, "components": schema["components"]},
                    format_checker=FormatChecker(),
                ).validate(response.json())
                return response

            booked = await request(
                "POST", "/api/sessions/{session_id}/bookings", values={"session_id": sid}
            )
            assert booked.status_code == 201
            aid = booked.json()["resource_id"]
            joined = await request(
                "POST", "/api/sessions/{session_id}/waitlist", user=2, values={"session_id": sid}
            )
            assert joined.status_code == 201
            await request("POST", "/api/bookings/{booking_id}/cancel", values={"booking_id": aid})
            offer = (await rows(world, Offer))[0]
            accepted = await request(
                "POST", "/api/offers/{offer_id}/accept", user=2, values={"offer_id": str(offer.id)}
            )
            assert accepted.status_code == 200
            bid = accepted.json()["resource_id"]
            await request("GET", "/api/me/bookings", user=2)
            await request(
                "GET", "/api/me/bookings/{booking_id}", user=2, values={"booking_id": bid}
            )
            credential = await request(
                "GET", "/api/me/bookings/{booking_id}/pass", user=2, values={"booking_id": bid}
            )
            code = credential.json()["short_code"]
            for status in (201, 200):
                checkin = await request(
                    "POST",
                    "/api/check-in/sessions/{session_id}",
                    user=4,
                    values={"session_id": sid},
                    json={"short_code": code},
                )
                assert checkin.status_code == status
            used = await request(
                "GET", "/api/me/bookings/{booking_id}/pass", user=2, values={"booking_id": bid}
            )
            assert used.json()["status"] == "USED" and used.json()["token"] is None
            denied = await request(
                "GET", "/api/admin/sessions/{session_id}", user=2, values={"session_id": sid}
            )
            assert denied.status_code == 403
            for template in (
                "/api/admin/sessions/{session_id}",
                "/api/admin/sessions/{session_id}/participants",
                "/api/check-in/sessions/{session_id}",
            ):
                await request("GET", template, user=4, values={"session_id": sid})
            await request("GET", "/api/admin/organizations", user=4)
            for suffix in ("venues", "sessions"):
                await request(
                    "GET",
                    "/api/admin/organizations/{organization_id}/" + suffix,
                    user=4,
                    values={"organization_id": str(world.org_id)},
                )
    await invariants(world)


async def test_every_data_api_check_runs_in_order_on_real_postgresql(world, settings):
    """Project-authored runner, NOT a claimed organizer evaluator implementation."""
    from mesto_est.auth.actor import Actor
    from mesto_est.participation.contracts import Action, Command
    from mesto_est.participation.service import ParticipationService

    service = ParticipationService(world.db)
    for action, user in [(Action.BOOK_SESSION, 0), (Action.JOIN_WAITLIST, 1)]:
        await service.execute(Command(action, Actor(world.users[user]), world.session_id, uuid4()))
    import asyncio

    config = yaml.safe_load(await asyncio.to_thread(DATA_API_PATH.read_text, encoding="utf-8"))
    app = create_app(settings.model_copy(update={"max_bot_token": SecretStr(TOKEN)}))
    schema = app.openapi()
    variables = {"session_id": str(world.session_id)}
    for role, uid in [("a", 1), ("b", 2), ("coordinator", 4)]:
        variables[f"auth_{role}"] = signed(
            {"auth_date": str(int(time.time())), "user": json.dumps({"id": uid})}
        )
    for key in ("join_key", "cancel_key", "accept_key", "cleanup_key"):
        variables[key] = str(uuid4())

    def resolve(value):
        if isinstance(value, str):
            pattern = r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}"
            if match := re.fullmatch(pattern, value):
                return variables[match[1]]
            return re.sub(pattern, lambda match: str(variables[match[1]]), value)
        if isinstance(value, dict):
            return {k: resolve(v) for k, v in value.items()}
        if isinstance(value, list):
            return [resolve(item) for item in value]
        return value

    def extract(data, path):
        # Only the simple object/array paths used by this fixture are supported.
        assert re.fullmatch(r"\$(?:\.[A-Za-z_][A-Za-z0-9_]*|\[\d+\])*", path), path
        value = data
        for match in re.finditer(r"\.([A-Za-z_][A-Za-z0-9_]*)|\[(\d+)\]", path):
            value = value[match[1]] if match[1] is not None else value[int(match[2])]
        return value

    results = {}
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:

            async def run_step(check):
                request = resolve(check.get("request", {}))
                kwargs = {
                    "headers": {
                        **config["api"].get("defaultHeaders", {}),
                        **request.get("headers", {}),
                    },
                    "params": request.get("query", {}),
                    "timeout": check.get("timeoutMs", 5000) / 1000,
                }
                if request.get("body") is not None:
                    kwargs["json"] = request["body"]
                response = await client.request(
                    check["method"], check["path"].format(**request.get("path", {})), **kwargs
                )
                expected = check["expected"]
                assert response.status_code in expected["statusCodes"], check["id"]
                content_type = expected.get("contentType", "application/json")
                assert response.headers["content-type"].startswith(content_type), check["id"]
                data = response.json()
                operation = schema["paths"][check["path"]][check["method"].lower()]
                contract = operation["responses"][str(response.status_code)]["content"][
                    "application/json"
                ]["schema"]
                Draft202012Validator(
                    {**contract, "components": schema["components"]},
                    format_checker=FormatChecker(),
                ).validate(data)
                assert set(expected.get("requiredFields", [])) <= data.keys(), check["id"]
                if "bodySchema" in expected:
                    Draft202012Validator(
                        expected["bodySchema"], format_checker=FormatChecker()
                    ).validate(data)
                for variable, path in check.get("extract", {}).items():
                    variables[variable] = extract(data, path)
                return data

            for check in config["checks"]:
                assert set(check.get("dependsOn", [])) <= results.keys(), check["id"]
                if check["id"] == "accept_b":
                    # Operator reads B's offer button payload privately, without clicking it.
                    # This isolated PostgreSQL fixture observes the same persisted offer.
                    variables["offer_b_id"] = str((await rows(world, Offer))[0].id)
                data = await run_step(check)
                results[check["id"]] = data
                if check["id"] == "capture_initial_a":
                    booking = next(
                        b
                        for b in await rows(world, Booking)
                        if str(b.id) == variables["booking_a_id"]
                    )
                    assert booking.session_id == world.session_id
                    assert booking.user_id == world.users[0]

            assert results["accept_b"]["resource_id"] == results["repeat_accept"]["resource_id"]
            assert results["checkin_b"]["check_in"] == results["repeat_checkin"]["check_in"]
            await invariants(world)
            bookings_before = {b.id for b in await rows(world, Booking)}
            checkins_before = {c.id for c in await rows(world, CheckIn)}
            assert len(bookings_before) == 2 and len(checkins_before) == 1
            for cleanup in config["cleanup"]:
                await run_step(cleanup)

            # Logical cleanup closes this fixture, retaining the historical evidence.
            bookings_after = await rows(world, Booking)
            assert {b.id for b in bookings_after} == bookings_before
            assert all(b.status == "CANCELLED" for b in bookings_after)
            assert {c.id for c in await rows(world, CheckIn)} == checkins_before
            assert all(p.revoked_at is not None for p in await rows(world, Pass))
            assert (await rows(world, EventSession))[0].status == "CANCELLED"
    await invariants(world)
