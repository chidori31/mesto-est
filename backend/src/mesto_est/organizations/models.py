from datetime import datetime
from enum import StrEnum
from uuid import UUID

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from mesto_est.db import Base
from mesto_est.model_support import IdentityMixin, TimestampMixin, status_type


class DeliveryState(StrEnum):
    UNKNOWN = "UNKNOWN"
    REACHABLE = "REACHABLE"
    UNREACHABLE = "UNREACHABLE"


class MembershipRole(StrEnum):
    COORDINATOR = "COORDINATOR"


class Organization(IdentityMixin, TimestampMixin, Base):
    __tablename__ = "organization"
    name: Mapped[str] = mapped_column(String(200))
    is_demo: Mapped[bool] = mapped_column(Boolean, server_default="false")
    demo_run_id: Mapped[UUID | None]


class MaxUser(IdentityMixin, TimestampMixin, Base):
    __tablename__ = "max_user"
    max_user_id: Mapped[int] = mapped_column(BigInteger, unique=True)
    bot_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    delivery_state: Mapped[DeliveryState] = mapped_column(
        status_type(DeliveryState, "delivery_state"), server_default="UNKNOWN"
    )


class OrganizerMembership(IdentityMixin, TimestampMixin, Base):
    __tablename__ = "organizer_membership"
    __table_args__ = (
        UniqueConstraint("organization_id", "user_id", name="uq_membership_org_user"),
    )
    organization_id: Mapped[UUID] = mapped_column(
        ForeignKey("organization.id", ondelete="RESTRICT")
    )
    user_id: Mapped[UUID] = mapped_column(ForeignKey("max_user.id", ondelete="RESTRICT"))
    role: Mapped[MembershipRole] = mapped_column(
        status_type(MembershipRole, "membership_role"), server_default="COORDINATOR"
    )
    active: Mapped[bool] = mapped_column(Boolean, server_default="true")


class Venue(IdentityMixin, TimestampMixin, Base):
    __tablename__ = "venue"
    __table_args__ = (UniqueConstraint("id", "organization_id", name="uq_venue_tenant"),)
    organization_id: Mapped[UUID] = mapped_column(
        ForeignKey("organization.id", ondelete="RESTRICT")
    )
    name: Mapped[str] = mapped_column(String(200))
    address: Mapped[str] = mapped_column(Text)
    timezone: Mapped[str] = mapped_column(String(64), server_default="Europe/Moscow")
