import re

from mesto_est.checkin.issuance import new_short_code, new_token


def test_opaque_generation_format_and_collision_sanity():
    # Statistical smoke, not an entropy proof: secrets uses the OS CSPRNG.
    tokens = [new_token() for _ in range(1000)]
    codes = [new_short_code() for _ in range(1000)]
    assert len(set(tokens)) == len(tokens) and len(set(codes)) == len(codes)
    assert all(re.fullmatch("[0-9a-f]{32}", x) for x in tokens)
    assert all(re.fullmatch("[0-9A-HJKMNP-TV-Z]{10}", x) for x in codes)
