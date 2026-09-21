import hashlib
import hmac
import json
from urllib.parse import quote

import pytest
from pydantic import ValidationError

from mesto_est.participation.contracts import DomainError
from mesto_est.settings import Settings

TOKEN = "unit-test-token-not-real"
NOW = 1800000000


def test_independent_node_crypto_vector():
    # Generated with node:crypto createHmac, independently of Python helper.
    raw = (
        "auth_date=1800000000&user=%7B%22id%22%3A42%7D&hash="
        "897debab34875e5324fc2c14146cac466d30180fda53cc3ab8cc980a20ed6945"
    )
    assert verify(raw).max_user_id == 42


def test_dev_rejects_connection_query_overrides():
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            database_url="postgresql://u@localhost/safe_dev?host=remote.example&database=production",
            app_env="development",
            dev_auth_enabled=True,
            dev_auth_secret="d" * 32,
            dev_max_user_id=1,
        )


def signed(fields=None):
    fields = fields or {"auth_date": str(NOW), "user": json.dumps({"id": 42}), "query_id": "test"}
    canonical = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    key = hmac.digest(b"WebAppData", TOKEN.encode(), "sha256")
    digest = hmac.new(key, canonical.encode(), hashlib.sha256).hexdigest()
    return "&".join(f"{k}={quote(v, safe='')}" for k, v in fields.items()) + "&hash=" + digest


def verify(raw):
    from mesto_est.auth.max_init_data import validate_init_data

    return validate_init_data(raw, TOKEN, now=NOW)


def test_valid_unknown_fields_unicode_plus_and_equals_are_signed_once():
    raw = signed(
        {
            "auth_date": str(NOW),
            "user": '{"id":42,"first_name":"Лена + %= &"}',
            "future_field": "a+b=c%20",
            "start_param": "b_abc",
        }
    )
    claims = verify(raw)
    assert claims.max_user_id == 42 and claims.start_param == "b_abc"
    assert "Лена" not in repr(claims)
    assert verify(raw.replace("a%2Bb", "a+b")).max_user_id == 42


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "hash=" + "0" * 64,
        "user=%GG",
        "a=1&a=2",
        "x=%FF",
        "auth_date=1&hash=a&hash=b",
        "user=x&&hash=y",
        "x" * 16385,
    ],
    ids=[
        "empty",
        "missing-user",
        "percent",
        "duplicate",
        "utf8",
        "hash-duplicate",
        "empty-pair",
        "oversize",
    ],
)
def test_malformed_data_rejected(raw):
    with pytest.raises(DomainError) as error:
        verify(raw)
    assert error.value.http_status == 401


def test_tampering_token_and_extra_unsigned_fields_rejected():
    for raw in (
        signed().replace("42", "43"),
        signed() + "&role=admin",
        signed() + "&user=%7B%22id%22%3A42%7D",
    ):
        with pytest.raises(DomainError):
            verify(raw)
    from mesto_est.auth.max_init_data import validate_init_data

    with pytest.raises(DomainError):
        validate_init_data(signed(), "another-token", now=NOW)


@pytest.mark.parametrize("age,accepted", [(3600, True), (3601, False), (-30, True), (-31, False)])
def test_freshness_boundaries(age, accepted):
    raw = signed({"auth_date": str(NOW - age), "user": '{"id":42}'})
    if accepted:
        assert verify(raw).max_user_id == 42
    else:
        with pytest.raises(DomainError) as error:
            verify(raw)
        assert error.value.code == "AUTH_EXPIRED"


@pytest.mark.parametrize(
    "user",
    [
        '{"id":true}',
        '{"id":"42"}',
        '{"id":0}',
        '{"id":42.0}',
        '{"id":1,"id":2}',
        '{"id":9223372036854775808}',
        "{}",
    ],
)
def test_invalid_signed_identity_is_rejected(user):
    with pytest.raises(DomainError):
        verify(signed({"auth_date": str(NOW), "user": user}))


@pytest.mark.parametrize(
    "settings",
    [
        {},
        {"app_env": "production"},
        {"app_env": "development", "host": "0.0.0.0"},
        {"app_env": "development", "database_url": "postgresql://user@localhost/real"},
        {"app_env": "development", "max_bot_token": "live-token"},
    ],
)
def test_dev_auth_cannot_be_enabled_in_production_or_unsafe_config(settings):
    values = {
        "database_url": "postgresql://user@localhost/mesto_dev",
        "dev_auth_enabled": True,
        "dev_auth_secret": "x" * 32,
        "dev_max_user_id": 42,
    }
    values.update(settings)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **values)
