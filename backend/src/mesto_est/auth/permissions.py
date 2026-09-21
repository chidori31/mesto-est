from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from mesto_est.auth.actor import Actor
from mesto_est.organizations.models import MembershipRole, OrganizerMembership
from mesto_est.participation.contracts import DomainError

__all__ = ["Actor", "require_coordinator"]


async def require_coordinator(tx: AsyncSession, actor: Actor, organization_id) -> None:
    membership = await tx.scalar(
        select(OrganizerMembership)
        .where(
            OrganizerMembership.organization_id == organization_id,
            OrganizerMembership.user_id == actor.user_id,
            OrganizerMembership.active.is_(True),
            OrganizerMembership.role == MembershipRole.COORDINATOR,
        )
        .with_for_update(read=True)
    )
    if membership is None:
        raise DomainError("FORBIDDEN", 403)
