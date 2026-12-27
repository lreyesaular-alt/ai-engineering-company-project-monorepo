from datetime import datetime, timedelta, timezone

import jwt
import pytest

from services.api.auth import security


TEST_KEY = "isolated-jwt-test-key-" * 3


@pytest.fixture(autouse=True)
def isolated_secret(monkeypatch):
    monkeypatch.setattr(security, "SECRET_KEY", TEST_KEY)


def test_valid_token():
    token = security.create_access_token(123)
    payload = security.decode_access_token(token)
    assert payload["sub"] == "123"
    assert "exp" in payload


@pytest.mark.parametrize("missing", ["exp", "sub"])
def test_missing_required_claim(missing):
    payload = {
        "sub": "123",
        "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
    }
    del payload[missing]
    token = jwt.encode(payload, TEST_KEY, algorithm="HS256")

    with pytest.raises(jwt.MissingRequiredClaimError):
        security.decode_access_token(token)


def test_expired_token():
    token = jwt.encode(
        {
            "sub": "123",
            "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
        },
        TEST_KEY,
        algorithm="HS256",
    )

    with pytest.raises(jwt.ExpiredSignatureError):
        security.decode_access_token(token)


def test_invalid_signature():
    token = jwt.encode(
        {
            "sub": "123",
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        },
        "different-test-signing-key-" * 3,
        algorithm="HS256",
    )

    with pytest.raises(jwt.InvalidSignatureError):
        security.decode_access_token(token)


def test_disallowed_algorithm():
    token = jwt.encode(
        {
            "sub": "123",
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        },
        TEST_KEY,
        algorithm="HS384",
    )

    with pytest.raises(jwt.InvalidAlgorithmError):
        security.decode_access_token(token)
