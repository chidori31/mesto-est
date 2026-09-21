from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Identity,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from mesto_est.db import Base
from mesto_est.model_support import IdentityMixin, TimestampMixin, status_type
from mesto_est.participation.states import BookingStatus, OfferStatus, SessionStatus, WaitlistStatus


class EventSession(IdentityMixin, TimestampMixin, Base):
    __tablename__ = "event_session"
    __table_args__ = (
        ForeignKeyConstraint(
            ["venue_id", "organization_id"],
            ["venue.id", "venue.organization_id"],
            name="fk_session_venue_tenant",
            ondelete="RESTRICT",
        ),
        CheckConstraint("capacity > 0", name="capacity_positive"),
        CheckConstraint("ends_at > starts_at", name="time_order"),
        Index("ix_session_org_starts", "organization_id", "starts_at", "id"),
    )
    organization_id: Mapped[UUID] = mapped_column(
        ForeignKey("organization.id", ondelete="RESTRICT")
    )
    venue_id: Mapped[UUID]
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, server_default="")
    instructions: Mapped[str] = mapped_column(Text, server_default="")
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    capacity: Mapped[int] = mapped_column(Integer)
    waitlist_enabled: Mapped[bool] = mapped_column(Boolean, server_default="true")
    status: Mapped[SessionStatus] = mapped_column(
        status_type(SessionStatus, "session_status"), server_default="DRAFT"
    )
    is_demo: Mapped[bool] = mapped_column(Boolean, server_default="false")
    demo_run_id: Mapped[UUID | None]


class WaitlistEntry(IdentityMixin, TimestampMixin, Base):
    __tablename__ = "waitlist_entry"
    __table_args__ = (
        UniqueConstraint("id", "session_id", "user_id", name="uq_waitlist_owner"),
        Index(
            "uq_waitlist_active",
            "session_id",
            "user_id",
            unique=True,
            postgresql_where=text("status IN ('WAITING', 'OFFERED')"),
        ),
        Index(
            "ix_waitlist_fifo",
            "session_id",
            "joined_at",
            "queue_seq",
            postgresql_where=text("status = 'WAITING'"),
        ),
    )
    session_id: Mapped[UUID] = mapped_column(ForeignKey("event_session.id", ondelete="RESTRICT"))
    user_id: Mapped[UUID] = mapped_column(ForeignKey("max_user.id", ondelete="RESTRICT"))
    status: Mapped[WaitlistStatus] = mapped_column(
        status_type(WaitlistStatus, "waitlist_status"), server_default="WAITING"
    )
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    queue_seq: Mapped[int] = mapped_column(BigInteger, Identity(always=True), unique=True)
    left_reason: Mapped[str | None] = mapped_column(String(64))


class Offer(IdentityMixin, TimestampMixin, Base):
    __tablename__ = "offer"
    __table_args__ = (
        ForeignKeyConstraint(
            ["waitlist_entry_id", "session_id", "user_id"],
            ["waitlist_entry.id", "waitlist_entry.session_id", "waitlist_entry.user_id"],
            name="fk_offer_entry_owner",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("waitlist_entry_id", name="uq_offer_entry"),
        UniqueConstraint("id", "session_id", "user_id", name="uq_offer_owner"),
        CheckConstraint("expires_at > created_at", name="expiry_order"),
        CheckConstraint(
            "(status = 'ACCEPTED') = (accepted_at IS NOT NULL)", name="accepted_timestamp"
        ),
        Index(
            "ix_offer_due", "expires_at", "session_id", postgresql_where=text("status = 'ACTIVE'")
        ),
        Index("ix_offer_session_active", "session_id", postgresql_where=text("status = 'ACTIVE'")),
    )
    session_id: Mapped[UUID]
    user_id: Mapped[UUID]
    waitlist_entry_id: Mapped[UUID]
    status: Mapped[OfferStatus] = mapped_column(
        status_type(OfferStatus, "offer_status"), server_default="ACTIVE"
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Booking(IdentityMixin, TimestampMixin, Base):
    __tablename__ = "booking"
    __table_args__ = (
        ForeignKeyConstraint(
            ["source_offer_id", "session_id", "user_id"],
            ["offer.id", "offer.session_id", "offer.user_id"],
            name="fk_booking_offer_owner",
            ondelete="RESTRICT",
        ),
        Index(
            "uq_booking_confirmed",
            "session_id",
            "user_id",
            unique=True,
            postgresql_where=text("status = 'CONFIRMED'"),
        ),
        Index(
            "uq_booking_source_offer",
            "source_offer_id",
            unique=True,
            postgresql_where=text("source_offer_id IS NOT NULL"),
        ),
        Index("ix_booking_user_created", "user_id", "created_at", "id"),
        CheckConstraint(
            "(status = 'CANCELLED') = (cancelled_at IS NOT NULL)", name="cancelled_timestamp"
        ),
    )
    session_id: Mapped[UUID] = mapped_column(ForeignKey("event_session.id", ondelete="RESTRICT"))
    user_id: Mapped[UUID] = mapped_column(ForeignKey("max_user.id", ondelete="RESTRICT"))
    status: Mapped[BookingStatus] = mapped_column(
        status_type(BookingStatus, "booking_status"), server_default="CONFIRMED"
    )
    source_offer_id: Mapped[UUID | None]
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancellation_reason: Mapped[str | None] = mapped_column(String(64))
