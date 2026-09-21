from datetime import UTC, datetime, timedelta

from mesto_est.participation.allocation import expired


def test_offer_deadline_equality_is_expired():
    deadline = datetime(2026, 9, 16, tzinfo=UTC)
    assert not expired(deadline, deadline - timedelta(microseconds=1))
    assert expired(deadline, deadline)
    assert expired(deadline, deadline + timedelta(microseconds=1))
