from datetime import datetime
from enum import StrEnum
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from mesto_est.db import Base
from mesto_est.model_support import IdentityMixin, TimestampMixin, status_type


class OutboxStatus(StrEnum):
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    SENT = "SENT"
    FAILED = "FAILED"
    SUPPRESSED = "SUPPRESSED"


class InboxStatus(StrEnum):
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    DONE = "DONE"
    FAILED = "FAILED"


class DeliveryMixin:
    attempts: Mapped[int] = mapped_column(Integer, server_default="0")
    next_attempt_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    claim_token: Mapped[UUID | None]
    last_error_code: Mapped[str | None] = mapped_column(String(64))


class NotificationOutbox(IdentityMixin, TimestampMixin, DeliveryMixin, Base):
    __tablename__ = "notification_outbox"
    __table_args__ = (
        UniqueConstraint("dedupe_key", name="uq_outbox_dedupe"),
        CheckConstraint("attempts >= 0", name="attempts_nonnegative"),
        CheckConstraint("jsonb_typeof(payload) = 'object'", name="payload_object"),
        CheckConstraint(
            "(status = 'PROCESSING' AND lease_until IS NOT NULL AND claim_token IS NOT NULL) "
            "OR (status <> 'PROCESSING' AND lease_until IS NULL AND claim_token IS NULL)",
            name="lease_consistent",
        ),
        Index(
            "ix_outbox_due", "next_attempt_at", "id", postgresql_where=text("status = 'PENDING'")
        ),
        Index(
            "ix_outbox_lease", "lease_until", "id", postgresql_where=text("status = 'PROCESSING'")
        ),
    )
    kind: Mapped[str] = mapped_column(String(64))
    aggregate_id: Mapped[UUID]
    recipient_user_id: Mapped[UUID] = mapped_column(ForeignKey("max_user.id", ondelete="RESTRICT"))
    dedupe_key: Mapped[str] = mapped_column(String(200))
    status: Mapped[OutboxStatus] = mapped_column(
        status_type(OutboxStatus, "outbox_status"), server_default="PENDING"
    )
    external_message_id: Mapped[str | None] = mapped_column(String(200))
    payload: Mapped[dict] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))


class MaxDeliveryBudget(Base):
    """One bot per database; a shared conservative request admission gate."""

    __tablename__ = "max_delivery_budget"
    __table_args__ = (CheckConstraint("id = 1", name="singleton"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    next_send_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class WebhookInbox(IdentityMixin, TimestampMixin, DeliveryMixin, Base):
    __tablename__ = "webhook_inbox"
    __table_args__ = (
        UniqueConstraint("delivery_hash", name="uq_inbox_delivery_hash"),
        CheckConstraint("delivery_hash ~ '^[0-9a-f]{64}$'", name="hash_format"),
        CheckConstraint("attempts >= 0", name="attempts_nonnegative"),
        CheckConstraint("jsonb_typeof(normalized_event) = 'object'", name="event_object"),
        CheckConstraint(
            "(status = 'PROCESSING' AND lease_until IS NOT NULL AND claim_token IS NOT NULL) "
            "OR (status <> 'PROCESSING' AND lease_until IS NULL AND claim_token IS NULL)",
            name="lease_consistent",
        ),
        Index("ix_inbox_due", "next_attempt_at", "id", postgresql_where=text("status = 'PENDING'")),
        Index(
            "ix_inbox_lease", "lease_until", "id", postgresql_where=text("status = 'PROCESSING'")
        ),
    )
    delivery_hash: Mapped[str] = mapped_column(String(64))
    normalized_event: Mapped[dict] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    status: Mapped[InboxStatus] = mapped_column(
        status_type(InboxStatus, "inbox_status"), server_default="PENDING"
    )
