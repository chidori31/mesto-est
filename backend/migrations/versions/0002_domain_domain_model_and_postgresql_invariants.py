"""Domain model and PostgreSQL invariants"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002_domain"
down_revision = "0001_baseline"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Frozen M2 schema. No imports from mutable application model definitions.
    op.create_table(
        "max_user",
        sa.Column("max_user_id", sa.BigInteger(), nullable=False),
        sa.Column("bot_started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "delivery_state",
            sa.Enum(
                "UNKNOWN",
                "REACHABLE",
                "UNREACHABLE",
                name="delivery_state",
                native_enum=False,
                create_constraint=True,
            ),
            server_default="UNKNOWN",
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_max_user")),
        sa.UniqueConstraint("max_user_id", name=op.f("uq_max_user_max_user_id")),
    )
    op.create_table(
        "organization",
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("is_demo", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("demo_run_id", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_organization")),
    )
    op.create_table(
        "webhook_inbox",
        sa.Column("delivery_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "normalized_event",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Enum(
                "PENDING",
                "PROCESSING",
                "DONE",
                "FAILED",
                name="inbox_status",
                native_enum=False,
                create_constraint=True,
            ),
            server_default="PENDING",
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "next_attempt_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("lease_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("claim_token", sa.Uuid(), nullable=True),
        sa.Column("last_error_code", sa.String(length=64), nullable=True),
        sa.CheckConstraint(
            "(status = 'PROCESSING' AND lease_until IS NOT NULL AND claim_token IS NOT NULL) "
            "OR (status <> 'PROCESSING' AND lease_until IS NULL AND claim_token IS NULL)",
            name=op.f("ck_webhook_inbox_lease_consistent"),
        ),
        sa.CheckConstraint(
            "delivery_hash ~ '^[0-9a-f]{64}$'", name=op.f("ck_webhook_inbox_hash_format")
        ),
        sa.CheckConstraint(
            "jsonb_typeof(normalized_event) = 'object'", name=op.f("ck_webhook_inbox_event_object")
        ),
        sa.CheckConstraint("attempts >= 0", name=op.f("ck_webhook_inbox_attempts_nonnegative")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_webhook_inbox")),
        sa.UniqueConstraint("delivery_hash", name="uq_inbox_delivery_hash"),
    )
    op.create_index(
        "ix_inbox_due",
        "webhook_inbox",
        ["next_attempt_at", "id"],
        unique=False,
        postgresql_where=sa.text("status = 'PENDING'"),
    )
    op.create_index(
        "ix_inbox_lease",
        "webhook_inbox",
        ["lease_until", "id"],
        unique=False,
        postgresql_where=sa.text("status = 'PROCESSING'"),
    )
    op.create_table(
        "audit_log",
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("aggregate_id", sa.Uuid(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("correlation_id", sa.Uuid(), nullable=False),
        sa.Column(
            "metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "jsonb_typeof(metadata) = 'object'", name=op.f("ck_audit_log_metadata_object")
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"],
            ["max_user.id"],
            name=op.f("fk_audit_log_actor_id_max_user"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audit_log")),
    )
    op.create_index(
        "ix_audit_aggregate_time", "audit_log", ["aggregate_id", "occurred_at", "id"], unique=False
    )
    op.create_table(
        "command_receipt",
        sa.Column("actor_id", sa.Uuid(), nullable=False),
        sa.Column("command_id", sa.Uuid(), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("request_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "resource_type",
            sa.Enum(
                "SESSION",
                "BOOKING",
                "WAITLIST_ENTRY",
                "OFFER",
                "PASS",
                name="resource_type",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("resource_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "request_hash ~ '^[0-9a-f]{64}$'", name=op.f("ck_command_receipt_hash_format")
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"],
            ["max_user.id"],
            name=op.f("fk_command_receipt_actor_id_max_user"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_command_receipt")),
        sa.UniqueConstraint("actor_id", "command_id", name="uq_receipt_actor_command"),
    )
    op.create_table(
        "notification_outbox",
        sa.Column("kind", sa.String(length=64), nullable=False),
        sa.Column("aggregate_id", sa.Uuid(), nullable=False),
        sa.Column("recipient_user_id", sa.Uuid(), nullable=False),
        sa.Column("dedupe_key", sa.String(length=200), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "PENDING",
                "PROCESSING",
                "SENT",
                "FAILED",
                "SUPPRESSED",
                name="outbox_status",
                native_enum=False,
                create_constraint=True,
            ),
            server_default="PENDING",
            nullable=False,
        ),
        sa.Column("external_message_id", sa.String(length=200), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "next_attempt_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("lease_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("claim_token", sa.Uuid(), nullable=True),
        sa.Column("last_error_code", sa.String(length=64), nullable=True),
        sa.CheckConstraint(
            "(status = 'PROCESSING' AND lease_until IS NOT NULL AND claim_token IS NOT NULL) "
            "OR (status <> 'PROCESSING' AND lease_until IS NULL AND claim_token IS NULL)",
            name=op.f("ck_notification_outbox_lease_consistent"),
        ),
        sa.CheckConstraint(
            "attempts >= 0", name=op.f("ck_notification_outbox_attempts_nonnegative")
        ),
        sa.ForeignKeyConstraint(
            ["recipient_user_id"],
            ["max_user.id"],
            name=op.f("fk_notification_outbox_recipient_user_id_max_user"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_notification_outbox")),
        sa.UniqueConstraint("dedupe_key", name="uq_outbox_dedupe"),
    )
    op.create_index(
        "ix_outbox_due",
        "notification_outbox",
        ["next_attempt_at", "id"],
        unique=False,
        postgresql_where=sa.text("status = 'PENDING'"),
    )
    op.create_index(
        "ix_outbox_lease",
        "notification_outbox",
        ["lease_until", "id"],
        unique=False,
        postgresql_where=sa.text("status = 'PROCESSING'"),
    )
    op.create_table(
        "organizer_membership",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "role",
            sa.Enum(
                "COORDINATOR", name="membership_role", native_enum=False, create_constraint=True
            ),
            server_default="COORDINATOR",
            nullable=False,
        ),
        sa.Column("active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organization.id"],
            name=op.f("fk_organizer_membership_organization_id_organization"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["max_user.id"],
            name=op.f("fk_organizer_membership_user_id_max_user"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_organizer_membership")),
        sa.UniqueConstraint("organization_id", "user_id", name="uq_membership_org_user"),
    )
    op.create_table(
        "venue",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("timezone", sa.String(length=64), server_default="Europe/Moscow", nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organization.id"],
            name=op.f("fk_venue_organization_id_organization"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_venue")),
        sa.UniqueConstraint("id", "organization_id", name="uq_venue_tenant"),
    )
    op.create_table(
        "event_session",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("venue_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), server_default="", nullable=False),
        sa.Column("instructions", sa.Text(), server_default="", nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("capacity", sa.Integer(), nullable=False),
        sa.Column("waitlist_enabled", sa.Boolean(), server_default="true", nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "DRAFT",
                "OPEN",
                "FULL",
                "CANCELLED",
                "COMPLETED",
                name="session_status",
                native_enum=False,
                create_constraint=True,
            ),
            server_default="DRAFT",
            nullable=False,
        ),
        sa.Column("is_demo", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("demo_run_id", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("capacity > 0", name=op.f("ck_event_session_capacity_positive")),
        sa.CheckConstraint("ends_at > starts_at", name=op.f("ck_event_session_time_order")),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organization.id"],
            name=op.f("fk_event_session_organization_id_organization"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["venue_id", "organization_id"],
            ["venue.id", "venue.organization_id"],
            name="fk_session_venue_tenant",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_event_session")),
    )
    op.create_index(
        "ix_session_org_starts",
        "event_session",
        ["organization_id", "starts_at", "id"],
        unique=False,
    )
    op.create_table(
        "waitlist_entry",
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "WAITING",
                "OFFERED",
                "FULFILLED",
                "LEFT",
                name="waitlist_status",
                native_enum=False,
                create_constraint=True,
            ),
            server_default="WAITING",
            nullable=False,
        ),
        sa.Column(
            "joined_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("queue_seq", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("left_reason", sa.String(length=64), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["event_session.id"],
            name=op.f("fk_waitlist_entry_session_id_event_session"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["max_user.id"],
            name=op.f("fk_waitlist_entry_user_id_max_user"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_waitlist_entry")),
        sa.UniqueConstraint("id", "session_id", "user_id", name="uq_waitlist_owner"),
        sa.UniqueConstraint("queue_seq", name=op.f("uq_waitlist_entry_queue_seq")),
    )
    op.create_index(
        "ix_waitlist_fifo",
        "waitlist_entry",
        ["session_id", "joined_at", "queue_seq"],
        unique=False,
        postgresql_where=sa.text("status = 'WAITING'"),
    )
    op.create_index(
        "uq_waitlist_active",
        "waitlist_entry",
        ["session_id", "user_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('WAITING', 'OFFERED')"),
    )
    op.create_table(
        "offer",
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("waitlist_entry_id", sa.Uuid(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "ACTIVE",
                "ACCEPTED",
                "DECLINED",
                "EXPIRED",
                "CANCELLED",
                name="offer_status",
                native_enum=False,
                create_constraint=True,
            ),
            server_default="ACTIVE",
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(status = 'ACCEPTED') = (accepted_at IS NOT NULL)",
            name=op.f("ck_offer_accepted_timestamp"),
        ),
        sa.CheckConstraint("expires_at > created_at", name=op.f("ck_offer_expiry_order")),
        sa.ForeignKeyConstraint(
            ["waitlist_entry_id", "session_id", "user_id"],
            ["waitlist_entry.id", "waitlist_entry.session_id", "waitlist_entry.user_id"],
            name="fk_offer_entry_owner",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_offer")),
        sa.UniqueConstraint("id", "session_id", "user_id", name="uq_offer_owner"),
        sa.UniqueConstraint("waitlist_entry_id", name="uq_offer_entry"),
    )
    op.create_index(
        "ix_offer_due",
        "offer",
        ["expires_at", "session_id"],
        unique=False,
        postgresql_where=sa.text("status = 'ACTIVE'"),
    )
    op.create_index(
        "ix_offer_session_active",
        "offer",
        ["session_id"],
        unique=False,
        postgresql_where=sa.text("status = 'ACTIVE'"),
    )
    op.create_table(
        "booking",
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "CONFIRMED",
                "CANCELLED",
                name="booking_status",
                native_enum=False,
                create_constraint=True,
            ),
            server_default="CONFIRMED",
            nullable=False,
        ),
        sa.Column("source_offer_id", sa.Uuid(), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancellation_reason", sa.String(length=64), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(status = 'CANCELLED') = (cancelled_at IS NOT NULL)",
            name=op.f("ck_booking_cancelled_timestamp"),
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["event_session.id"],
            name=op.f("fk_booking_session_id_event_session"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["source_offer_id", "session_id", "user_id"],
            ["offer.id", "offer.session_id", "offer.user_id"],
            name="fk_booking_offer_owner",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["max_user.id"],
            name=op.f("fk_booking_user_id_max_user"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_booking")),
    )
    op.create_index(
        "ix_booking_user_created", "booking", ["user_id", "created_at", "id"], unique=False
    )
    op.create_index(
        "uq_booking_confirmed",
        "booking",
        ["session_id", "user_id"],
        unique=True,
        postgresql_where=sa.text("status = 'CONFIRMED'"),
    )
    op.create_index(
        "uq_booking_source_offer",
        "booking",
        ["source_offer_id"],
        unique=True,
        postgresql_where=sa.text("source_offer_id IS NOT NULL"),
    )
    op.create_table(
        "pass",
        sa.Column("booking_id", sa.Uuid(), nullable=False),
        sa.Column("token", sa.String(length=32), nullable=False),
        sa.Column("short_code", sa.String(length=10), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "short_code ~ '^[0-9A-HJKMNP-TV-Z]{10}$'", name=op.f("ck_pass_code_format")
        ),
        sa.CheckConstraint("token ~ '^[0-9a-f]{32}$'", name=op.f("ck_pass_token_format")),
        sa.ForeignKeyConstraint(
            ["booking_id"],
            ["booking.id"],
            name=op.f("fk_pass_booking_id_booking"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_pass")),
        sa.UniqueConstraint("booking_id", name="uq_pass_booking"),
        sa.UniqueConstraint("short_code", name="uq_pass_short_code"),
        sa.UniqueConstraint("token", name="uq_pass_token"),
    )
    op.create_table(
        "check_in",
        sa.Column("pass_id", sa.Uuid(), nullable=False),
        sa.Column(
            "checked_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("checked_by", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["checked_by"],
            ["max_user.id"],
            name=op.f("fk_check_in_checked_by_max_user"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["pass_id"], ["pass.id"], name=op.f("fk_check_in_pass_id_pass"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_check_in")),
        sa.UniqueConstraint("pass_id", name="uq_check_in_pass"),
    )
    # ### end Alembic commands ###


def downgrade() -> None:
    # ### commands auto generated by Alembic - please adjust! ###
    op.drop_table("check_in")
    op.drop_table("pass")
    op.drop_index(
        "uq_booking_source_offer",
        table_name="booking",
        postgresql_where=sa.text("source_offer_id IS NOT NULL"),
    )
    op.drop_index(
        "uq_booking_confirmed",
        table_name="booking",
        postgresql_where=sa.text("status = 'CONFIRMED'"),
    )
    op.drop_index("ix_booking_user_created", table_name="booking")
    op.drop_table("booking")
    op.drop_index(
        "ix_offer_session_active", table_name="offer", postgresql_where=sa.text("status = 'ACTIVE'")
    )
    op.drop_index("ix_offer_due", table_name="offer", postgresql_where=sa.text("status = 'ACTIVE'"))
    op.drop_table("offer")
    op.drop_index(
        "uq_waitlist_active",
        table_name="waitlist_entry",
        postgresql_where=sa.text("status IN ('WAITING', 'OFFERED')"),
    )
    op.drop_index(
        "ix_waitlist_fifo",
        table_name="waitlist_entry",
        postgresql_where=sa.text("status = 'WAITING'"),
    )
    op.drop_table("waitlist_entry")
    op.drop_index("ix_session_org_starts", table_name="event_session")
    op.drop_table("event_session")
    op.drop_table("venue")
    op.drop_table("organizer_membership")
    op.drop_index(
        "ix_outbox_lease",
        table_name="notification_outbox",
        postgresql_where=sa.text("status = 'PROCESSING'"),
    )
    op.drop_index(
        "ix_outbox_due",
        table_name="notification_outbox",
        postgresql_where=sa.text("status = 'PENDING'"),
    )
    op.drop_table("notification_outbox")
    op.drop_table("command_receipt")
    op.drop_index("ix_audit_aggregate_time", table_name="audit_log")
    op.drop_table("audit_log")
    op.drop_index(
        "ix_inbox_lease",
        table_name="webhook_inbox",
        postgresql_where=sa.text("status = 'PROCESSING'"),
    )
    op.drop_index(
        "ix_inbox_due", table_name="webhook_inbox", postgresql_where=sa.text("status = 'PENDING'")
    )
    op.drop_table("webhook_inbox")
    op.drop_table("organization")
    op.drop_table("max_user")
    # ### end Alembic commands ###
