from datetime import datetime
from enum import StrEnum
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from mesto_est.db import Base
from mesto_est.model_support import CreatedMixin, IdentityMixin, status_type


class ResourceType(StrEnum):
    SESSION = "SESSION"
    BOOKING = "BOOKING"
    WAITLIST_ENTRY = "WAITLIST_ENTRY"
    OFFER = "OFFER"
    PASS = "PASS"


class AuditLog(IdentityMixin, CreatedMixin, Base):
    """Append-only by application policy; owner SQL privileges are not a security boundary."""

    __tablename__ = "audit_log"
    __table_args__ = (
        CheckConstraint("jsonb_typeof(metadata) = 'object'", name="metadata_object"),
        Index("ix_audit_aggregate_time", "aggregate_id", "occurred_at", "id"),
    )
    event_type: Mapped[str] = mapped_column(String(64))
    aggregate_id: Mapped[UUID]
    actor_id: Mapped[UUID | None] = mapped_column(ForeignKey("max_user.id", ondelete="RESTRICT"))
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    correlation_id: Mapped[UUID]
    details: Mapped[dict] = mapped_column("metadata", JSONB, server_default=text("'{}'::jsonb"))


class CommandReceipt(IdentityMixin, CreatedMixin, Base):
    __tablename__ = "command_receipt"
    __table_args__ = (
        UniqueConstraint("actor_id", "command_id", name="uq_receipt_actor_command"),
        CheckConstraint("request_hash ~ '^[0-9a-f]{64}$'", name="hash_format"),
    )
    actor_id: Mapped[UUID] = mapped_column(ForeignKey("max_user.id", ondelete="RESTRICT"))
    command_id: Mapped[UUID]
    action: Mapped[str] = mapped_column(String(64))
    request_hash: Mapped[str] = mapped_column(String(64))
    resource_type: Mapped[ResourceType] = mapped_column(status_type(ResourceType, "resource_type"))
    resource_id: Mapped[UUID]
