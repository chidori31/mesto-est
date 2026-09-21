from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

pytestmark = pytest.mark.integration
TABLES = {
    "organization",
    "organizer_membership",
    "max_user",
    "venue",
    "event_session",
    "booking",
    "waitlist_entry",
    "offer",
    "pass",
    "check_in",
    "notification_outbox",
    "audit_log",
    "webhook_inbox",
    "command_receipt",
}


async def insert(conn, table, **values):
    # Identifiers are fixed test code, never external input. Values are always bound.
    values.setdefault("id", uuid4())
    columns = ", ".join(values)
    params = ", ".join(":" + key for key in values)
    await conn.execute(text(f'INSERT INTO "{table}" ({columns}) VALUES ({params})'), values)
    return values["id"]


async def scenario(conn):
    tables = await conn.run_sync(lambda c: set(inspect(c).get_table_names()))
    assert TABLES <= tables, "M2 domain migration is not installed"
    org = await insert(conn, "organization", name="Demo")
    other_org = await insert(conn, "organization", name="Other")
    user = await insert(conn, "max_user", max_user_id=100)
    other_user = await insert(conn, "max_user", max_user_id=101)
    venue = await insert(conn, "venue", organization_id=org, name="Hall", address="Test")
    start = datetime.now(UTC) + timedelta(days=1)
    fields = dict(
        organization_id=org,
        venue_id=venue,
        title="Session",
        starts_at=start,
        ends_at=start + timedelta(hours=1),
        capacity=1,
    )
    session = await insert(conn, "event_session", **fields)
    other_session = await insert(conn, "event_session", **fields)
    return dict(
        org=org,
        other_org=other_org,
        user=user,
        other_user=other_user,
        venue=venue,
        session=session,
        other_session=other_session,
        fields=fields,
    )


@asynccontextmanager
async def rejected(conn, constraint):
    # Savepoint isolates the failed SQL; check the actual PostgreSQL constraint name.
    with pytest.raises(IntegrityError) as error:
        async with conn.begin_nested():
            yield
    assert error.value.orig.__cause__.constraint_name == constraint


async def test_domain_tables_installed(connection):
    tables = await connection.run_sync(lambda c: set(inspect(c).get_table_names()))
    assert tables == TABLES | {"alembic_version", "max_delivery_budget"}


async def test_duplicate_active_booking_and_rebooking_after_cancel(connection):
    s = await scenario(connection)
    fields = dict(session_id=s["session"], user_id=s["user"])
    booking = await insert(connection, "booking", **fields)
    async with rejected(connection, "uq_booking_confirmed"):
        await insert(connection, "booking", **fields)
    await connection.execute(
        text("UPDATE booking SET status='CANCELLED', cancelled_at=now() WHERE id=:id"),
        {"id": booking},
    )
    await insert(connection, "booking", **fields)
    assert await connection.scalar(text("SELECT count(*) FROM booking")) == 2


@pytest.mark.parametrize(
    "first,second",
    [
        ("WAITING", "WAITING"),
        ("WAITING", "OFFERED"),
        ("OFFERED", "WAITING"),
        ("OFFERED", "OFFERED"),
    ],
)
async def test_duplicate_active_waitlist_rejected(connection, first, second):
    s = await scenario(connection)
    fields = dict(session_id=s["session"], user_id=s["user"])
    entry = await insert(connection, "waitlist_entry", status=first, **fields)
    async with rejected(connection, "uq_waitlist_active"):
        await insert(connection, "waitlist_entry", status=second, **fields)
    await connection.execute(
        text("UPDATE waitlist_entry SET status='LEFT' WHERE id=:id"), {"id": entry}
    )
    await insert(connection, "waitlist_entry", **fields)
    seqs = (
        await connection.scalars(text("SELECT queue_seq FROM waitlist_entry ORDER BY queue_seq"))
    ).all()
    assert len(seqs) == 2 and seqs[1] > seqs[0]


@pytest.mark.parametrize("wrong", ["user", "session", "entry"])
async def test_offer_cannot_reference_wrong_entry_owner_or_session(connection, wrong):
    s = await scenario(connection)
    entry = await insert(connection, "waitlist_entry", session_id=s["session"], user_id=s["user"])
    fields = dict(
        session_id=s["session"],
        user_id=s["user"],
        waitlist_entry_id=entry,
        expires_at=datetime.now(UTC) + timedelta(minutes=20),
    )
    fields[{"user": "user_id", "session": "session_id", "entry": "waitlist_entry_id"}[wrong]] = (
        uuid4() if wrong == "entry" else s["other_" + wrong]
    )
    async with rejected(connection, "fk_offer_entry_owner"):
        await insert(connection, "offer", **fields)


async def test_offer_single_attempt_and_booking_source_integrity(connection):
    s = await scenario(connection)
    entry = await insert(connection, "waitlist_entry", session_id=s["session"], user_id=s["user"])
    fields = dict(
        session_id=s["session"],
        user_id=s["user"],
        waitlist_entry_id=entry,
        expires_at=datetime.now(UTC) + timedelta(minutes=20),
    )
    offer = await insert(connection, "offer", **fields)
    async with rejected(connection, "uq_offer_entry"):
        await insert(connection, "offer", **fields)
    for overrides in ({"user_id": s["other_user"]}, {"session_id": s["other_session"]}):
        async with rejected(connection, "fk_booking_offer_owner"):
            await insert(
                connection,
                "booking",
                **(
                    dict(session_id=s["session"], user_id=s["user"], source_offer_id=offer)
                    | overrides
                ),
            )
    booking = await insert(
        connection, "booking", session_id=s["session"], user_id=s["user"], source_offer_id=offer
    )
    await connection.execute(
        text("UPDATE booking SET status='CANCELLED', cancelled_at=now() WHERE id=:id"),
        {"id": booking},
    )
    async with rejected(connection, "uq_booking_source_offer"):
        await insert(
            connection, "booking", session_id=s["session"], user_id=s["user"], source_offer_id=offer
        )


async def test_pass_checkin_uniqueness_and_restrict_delete(connection):
    s = await scenario(connection)
    booking = await insert(connection, "booking", session_id=s["session"], user_id=s["user"])
    pass_id = await insert(
        connection, "pass", booking_id=booking, token="a" * 32, short_code="0123456789"
    )
    async with rejected(connection, "uq_pass_booking"):
        await insert(
            connection, "pass", booking_id=booking, token="b" * 32, short_code="ABCDEF0123"
        )
    await insert(connection, "check_in", pass_id=pass_id, checked_by=s["other_user"])
    async with rejected(connection, "uq_check_in_pass"):
        await insert(connection, "check_in", pass_id=pass_id, checked_by=s["other_user"])
    async with rejected(connection, "fk_check_in_pass_id_pass"):
        await connection.execute(text('DELETE FROM "pass" WHERE id=:id'), {"id": pass_id})
    async with rejected(connection, "fk_pass_booking_id_booking"):
        await connection.execute(text("DELETE FROM booking WHERE id=:id"), {"id": booking})


@pytest.mark.parametrize(
    "override,constraint",
    [
        ({"capacity": 0}, "ck_event_session_capacity_positive"),
        ({"capacity": -1}, "ck_event_session_capacity_positive"),
        ({"ends_at": datetime(2000, 1, 1, tzinfo=UTC)}, "ck_event_session_time_order"),
        ({"status": "UNKNOWN"}, "ck_event_session_session_status"),
    ],
)
async def test_session_checks(connection, override, constraint):
    s = await scenario(connection)
    async with rejected(connection, constraint):
        await insert(connection, "event_session", **(s["fields"] | override))


async def test_cross_tenant_venue_rejected(connection):
    s = await scenario(connection)
    async with rejected(connection, "fk_session_venue_tenant"):
        await insert(
            connection, "event_session", **(s["fields"] | {"organization_id": s["other_org"]})
        )


async def test_missing_user_and_membership_duplicate_rejected(connection):
    s = await scenario(connection)
    async with rejected(connection, "fk_booking_user_id_max_user"):
        await insert(connection, "booking", session_id=s["session"], user_id=uuid4())
    await insert(connection, "organizer_membership", organization_id=s["org"], user_id=s["user"])
    async with rejected(connection, "uq_membership_org_user"):
        await insert(
            connection, "organizer_membership", organization_id=s["org"], user_id=s["user"]
        )


async def test_technical_deduplication(connection):
    s = await scenario(connection)
    rows = [
        (
            "notification_outbox",
            dict(
                kind="offer_created",
                aggregate_id=uuid4(),
                recipient_user_id=s["user"],
                dedupe_key="offer:one",
            ),
            "uq_outbox_dedupe",
        ),
        ("webhook_inbox", dict(delivery_hash="a" * 64), "uq_inbox_delivery_hash"),
        (
            "command_receipt",
            dict(
                actor_id=s["user"],
                command_id=uuid4(),
                action="join",
                request_hash="b" * 64,
                resource_type="WAITLIST_ENTRY",
                resource_id=uuid4(),
            ),
            "uq_receipt_actor_command",
        ),
    ]
    for table, fields, constraint in rows:
        await insert(connection, table, **fields)
        async with rejected(connection, constraint):
            await insert(connection, table, **fields)


async def test_database_indexes_and_constraints_exist(connection):
    await scenario(connection)
    indexes = dict(
        (
            await connection.execute(
                text("SELECT indexname, indexdef FROM pg_indexes WHERE schemaname='public'")
            )
        ).all()
    )
    for name in [
        "uq_booking_confirmed",
        "uq_waitlist_active",
        "ix_waitlist_fifo",
        "ix_offer_due",
        "ix_outbox_due",
        "ix_outbox_lease",
        "ix_inbox_due",
    ]:
        assert name in indexes
    assert (
        "WHERE" in indexes["uq_booking_confirmed"]
        and "CONFIRMED" in indexes["uq_booking_confirmed"]
    )
    assert "WAITING" in indexes["uq_waitlist_active"] and "OFFERED" in indexes["uq_waitlist_active"]
    constraints = set(
        await connection.scalars(
            text("SELECT conname FROM pg_constraint WHERE connamespace='public'::regnamespace")
        )
    )
    assert {
        "fk_offer_entry_owner",
        "fk_booking_offer_owner",
        "fk_session_venue_tenant",
        "uq_check_in_pass",
        "ck_event_session_capacity_positive",
    } <= constraints


async def test_status_roundtrip_uses_domain_enum(connection):
    s = await scenario(connection)
    from sqlalchemy.ext.asyncio import AsyncSession

    from mesto_est.participation.models import Booking
    from mesto_est.participation.states import BookingStatus

    row_id = await insert(connection, "booking", session_id=s["session"], user_id=s["user"])
    async with AsyncSession(bind=connection) as session:
        booking = await session.get(Booking, row_id)
        assert booking.status is BookingStatus.CONFIRMED
        assert booking.created_at.tzinfo is not None


@pytest.mark.parametrize(
    "table,status,constraint",
    [
        ("booking", "INVALID", "ck_booking_booking_status"),
        ("waitlist_entry", "INVALID", "ck_waitlist_entry_waitlist_status"),
        ("offer", "INVALID", "ck_offer_offer_status"),
    ],
)
async def test_raw_sql_cannot_persist_unknown_status(connection, table, status, constraint):
    s = await scenario(connection)
    fields = dict(session_id=s["session"], user_id=s["user"], status=status)
    if table == "offer":
        fields["waitlist_entry_id"] = await insert(
            connection, "waitlist_entry", session_id=s["session"], user_id=s["user"]
        )
        fields["expires_at"] = datetime.now(UTC) + timedelta(minutes=20)
    async with rejected(connection, constraint):
        await insert(connection, table, **fields)


async def test_pass_token_and_short_code_cannot_be_reused(connection):
    s = await scenario(connection)
    first = await insert(connection, "booking", session_id=s["session"], user_id=s["user"])
    second = await insert(connection, "booking", session_id=s["session"], user_id=s["other_user"])
    await insert(connection, "pass", booking_id=first, token="a" * 32, short_code="0123456789")
    async with rejected(connection, "uq_pass_token"):
        await insert(connection, "pass", booking_id=second, token="a" * 32, short_code="ABCDEF0123")
    async with rejected(connection, "uq_pass_short_code"):
        await insert(connection, "pass", booking_id=second, token="b" * 32, short_code="0123456789")


async def test_local_status_timestamps_and_lease_consistency(connection):
    s = await scenario(connection)
    async with rejected(connection, "ck_booking_cancelled_timestamp"):
        await insert(
            connection, "booking", session_id=s["session"], user_id=s["user"], status="CANCELLED"
        )
    entry = await insert(connection, "waitlist_entry", session_id=s["session"], user_id=s["user"])
    async with rejected(connection, "ck_offer_accepted_timestamp"):
        await insert(
            connection,
            "offer",
            session_id=s["session"],
            user_id=s["user"],
            waitlist_entry_id=entry,
            status="ACCEPTED",
            expires_at=datetime.now(UTC) + timedelta(minutes=20),
        )
    async with rejected(connection, "ck_notification_outbox_lease_consistent"):
        await insert(
            connection,
            "notification_outbox",
            kind="offer_created",
            aggregate_id=uuid4(),
            recipient_user_id=s["user"],
            dedupe_key="lease:test",
            status="PROCESSING",
        )


async def test_every_model_has_uuid_pk_timestamp_and_restrict_fks(connection):
    await scenario(connection)
    for table in TABLES:
        pk, columns, fks = await connection.run_sync(
            lambda c, table=table: (
                inspect(c).get_pk_constraint(table),
                inspect(c).get_columns(table),
                inspect(c).get_foreign_keys(table),
            )
        )
        assert pk["constrained_columns"] == ["id"]
        fields = {column["name"]: column for column in columns}
        assert str(fields["id"]["type"]) == "UUID"
        assert not fields["created_at"]["nullable"]
        assert fields["created_at"]["type"].timezone
        assert all(fk["options"]["ondelete"] == "RESTRICT" for fk in fks)
