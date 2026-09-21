from datetime import datetime
from enum import StrEnum
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from mesto_est.db import Base
from mesto_est.model_support import CreatedMixin, IdentityMixin


class PassState(StrEnum):
    """Derived presentation, never a writable status column."""

    VALID = "VALID"
    USED = "USED"
    REVOKED = "REVOKED"
    CLOSED = "CLOSED"


class Pass(IdentityMixin, CreatedMixin, Base):
    __tablename__ = "pass"
    __table_args__ = (
        UniqueConstraint("booking_id", name="uq_pass_booking"),
        UniqueConstraint("token", name="uq_pass_token"),
        UniqueConstraint("short_code", name="uq_pass_short_code"),
        CheckConstraint("token ~ '^[0-9a-f]{32}$'", name="token_format"),
        CheckConstraint("short_code ~ '^[0-9A-HJKMNP-TV-Z]{10}$'", name="code_format"),
    )
    booking_id: Mapped[UUID] = mapped_column(ForeignKey("booking.id", ondelete="RESTRICT"))
    token: Mapped[str] = mapped_column(String(32))
    short_code: Mapped[str] = mapped_column(String(10))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CheckIn(IdentityMixin, CreatedMixin, Base):
    __tablename__ = "check_in"
    __table_args__ = (UniqueConstraint("pass_id", name="uq_check_in_pass"),)
    pass_id: Mapped[UUID] = mapped_column(ForeignKey("pass.id", ondelete="RESTRICT"))
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    checked_by: Mapped[UUID] = mapped_column(ForeignKey("max_user.id", ondelete="RESTRICT"))
