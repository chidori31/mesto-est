from contextlib import asynccontextmanager
from uuid import uuid4

import pytest
from sqlalchemy import select, text


async def invoke(world, action, user=0, target=None, key=None):
    from mesto_est.auth.permissions import Actor
    from mesto_est.participation.contracts import Action, Command
    from mesto_est.participation.service import ParticipationService

    return await ParticipationService(world.db).execute(
        Command(
            Action(action), Actor(world.users[user]), target or world.session_id, key or uuid4()
        )
    )


@asynccontextmanager
async def rejects(code):
    from mesto_est.participation.contracts import DomainError

    with pytest.raises(DomainError) as error:
        yield
    assert error.value.code == code


async def rows(world, model):
    async with world.db.session() as tx:
        return (await tx.scalars(select(model).order_by(model.created_at, model.id))).all()


async def invariants(world):
    from mesto_est.models import Booking, EventSession, Offer, WaitlistEntry

    bookings = await rows(world, Booking)
    offers = await rows(world, Offer)
    entries = await rows(world, WaitlistEntry)
    for event in await rows(world, EventSession):
        confirmed = [b for b in bookings if b.session_id == event.id and b.status == "CONFIRMED"]
        active = [o for o in offers if o.session_id == event.id and o.status == "ACTIVE"]
        active_entries = [
            e for e in entries if e.session_id == event.id and e.status in {"WAITING", "OFFERED"}
        ]
        assert len(confirmed) + len(active) <= event.capacity
        if event.status == "CANCELLED":
            assert not confirmed and not active and not active_entries
        if event.status == "COMPLETED":
            assert not active and not active_entries
        if event.status in {"OPEN", "FULL"}:
            assert (event.status == "FULL") == (len(confirmed) + len(active) == event.capacity)
        for booking in confirmed:
            assert not any(
                e.session_id == booking.session_id
                and e.user_id == booking.user_id
                and e.status in {"WAITING", "OFFERED"}
                for e in entries
            )
    for offer in offers:
        entry = next(e for e in entries if e.id == offer.waitlist_entry_id)
        assert (entry.session_id, entry.user_id) == (offer.session_id, offer.user_id)
        if offer.status == "ACTIVE":
            assert entry.status == "OFFERED"
        if offer.status == "ACCEPTED":
            assert entry.status == "FULFILLED"
            assert len([b for b in bookings if b.source_offer_id == offer.id]) == 1
    for entry in entries:
        if entry.status == "OFFERED":
            assert any(o.waitlist_entry_id == entry.id and o.status == "ACTIVE" for o in offers)


async def change(world, sql, **params):
    async with world.db.transaction() as tx:
        await tx.execute(text(sql), params)


async def waiting_offer(world):
    booked = await invoke(world, "book_session")
    joined = await invoke(world, "join_waitlist", user=1)
    await invoke(world, "cancel_booking", target=booked.resource_id)
    from mesto_est.models import Offer

    offer = (await rows(world, Offer))[0]
    return booked, joined, offer
