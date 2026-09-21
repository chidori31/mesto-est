"""Explicit model registry: import once before using metadata or Alembic autogenerate."""

from mesto_est.audit import AuditLog, CommandReceipt
from mesto_est.checkin.models import CheckIn, Pass
from mesto_est.messaging.models import NotificationOutbox, WebhookInbox
from mesto_est.organizations.models import MaxUser, Organization, OrganizerMembership, Venue
from mesto_est.participation.models import Booking, EventSession, Offer, WaitlistEntry

__all__ = [
    "AuditLog",
    "Booking",
    "CheckIn",
    "CommandReceipt",
    "EventSession",
    "MaxUser",
    "NotificationOutbox",
    "Offer",
    "Organization",
    "OrganizerMembership",
    "Pass",
    "Venue",
    "WaitlistEntry",
    "WebhookInbox",
]
