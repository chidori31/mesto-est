"""Trusted operator CLI only; deliberately not exposed over HTTP."""

import argparse
import asyncio
from uuid import UUID, uuid4

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert

from mesto_est.db import Database
from mesto_est.models import AuditLog, MaxUser, Organization, OrganizerMembership
from mesto_est.settings import Settings


async def set_membership(database, organization_id, max_user_id, active):
    if not 0 < max_user_id < 2**63:
        raise ValueError("MAX user ID must be a positive bigint")
    async with database.transaction() as tx:
        if await tx.get(Organization, organization_id) is None:
            raise ValueError("Organization must already exist")
        # Do not UPDATE MaxUser: a unique-key update blocks AuditLog's FK check,
        # reversing the membership -> user key-share order of coordinator writes.
        await tx.execute(
            insert(MaxUser)
            .values(max_user_id=max_user_id)
            .on_conflict_do_nothing(index_elements=[MaxUser.max_user_id])
        )
        user_id = await tx.scalar(select(MaxUser.id).where(MaxUser.max_user_id == max_user_id))
        if active:
            mutation = (
                insert(OrganizerMembership)
                .values(
                    organization_id=organization_id,
                    user_id=user_id,
                    role="COORDINATOR",
                    active=True,
                )
                .on_conflict_do_update(
                    constraint="uq_membership_org_user",
                    set_={"active": True, "updated_at": func.now()},
                    where=OrganizerMembership.active.is_(False),
                )
            )
        else:
            mutation = (
                update(OrganizerMembership)
                .where(
                    OrganizerMembership.organization_id == organization_id,
                    OrganizerMembership.user_id == user_id,
                    OrganizerMembership.active.is_(True),
                )
                .values(active=False)
            )
        changed = await tx.scalar(mutation.returning(OrganizerMembership.id))
        if changed is None:
            return
        tx.add(
            AuditLog(
                event_type="membership_granted" if active else "membership_revoked",
                aggregate_id=changed,
                actor_id=None,
                correlation_id=uuid4(),
                details={"source": "trusted_operator_cli"},
            )
        )


async def run(args):
    db = Database(Settings())
    try:
        await set_membership(db, args.organization, args.max_user_id, args.action == "grant")
    finally:
        await db.close()


def main():
    parser = argparse.ArgumentParser(description="Trusted operator: coordinator membership")
    parser.add_argument("--organization", type=UUID, required=True)
    parser.add_argument("--max-user-id", type=int, required=True)
    parser.add_argument("--action", choices=["grant", "revoke"], required=True)
    args = parser.parse_args()
    try:
        asyncio.run(run(args))
    except ValueError as exc:
        parser.exit(2, f"{exc}\n")
    except Exception:
        parser.exit(1, "Membership update failed; check database availability.\n")
    print("Membership updated.")


if __name__ == "__main__":
    main()
