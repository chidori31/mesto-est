"""Called inside the booking transaction while its EventSession is locked."""

import secrets
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from mesto_est.checkin.models import Pass
from mesto_est.participation.contracts import DomainError

ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def new_token():
    return secrets.token_hex(16)


def new_short_code():
    return "".join(secrets.choice(ALPHABET) for _ in range(10))


async def issue_pass(tx, booking_id):
    await tx.flush()
    existing = await tx.scalar(select(Pass).where(Pass.booking_id == booking_id))
    if existing is not None:
        return existing
    for _ in range(3):
        credential = Pass(
            id=uuid4(), booking_id=booking_id, token=new_token(), short_code=new_short_code()
        )
        try:
            async with tx.begin_nested():
                tx.add(credential)
                await tx.flush()
            return credential
        except IntegrityError as exc:
            constraint = getattr(exc.orig.__cause__, "constraint_name", None)
            if constraint not in {"uq_pass_token", "uq_pass_short_code"}:
                raise
    raise DomainError("PASS_ISSUANCE_FAILED", 503)
