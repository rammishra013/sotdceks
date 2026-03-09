"""
Tests for password hashing and cryptographic security utilities.

Tests cover:
- bcrypt hashing produces valid hashes
- Password verification works correctly
- bcrypt is used directly (not passlib)
- SHA-256 token hashing for refresh tokens
- JWT creation and validation
- JWT contains expected claims
"""

from datetime import datetime, timedelta, timezone

import pytest
import bcrypt
from jose import jwt, JWTError

from app.config import settings

TEST_PASSWORD = "TestP@ssword1!"  # NOSONAR — test credential, not a real password

from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_password_hash,
    hash_token,
    verify_password,
)


# ---------------------------------------------------------------------------
# Password hashing
# ---------------------------------------------------------------------------

def test_password_hash_is_bcrypt():
    """get_password_hash should produce a bcrypt hash (starts with $2b$)."""
    h = get_password_hash(TEST_PASSWORD)
    assert h.startswith("$2b$"), f"Hash doesn't look like bcrypt: {h[:10]}"


def test_password_hash_unique():
    """Two calls to get_password_hash with the same input should produce different hashes."""
    h1 = get_password_hash(TEST_PASSWORD)
    h2 = get_password_hash(TEST_PASSWORD)
    assert h1 != h2, "bcrypt should use random salts"


def test_verify_password_correct():
    """verify_password should return True for a correct password."""
    h = get_password_hash(TEST_PASSWORD)
    assert verify_password(TEST_PASSWORD, h) is True


def test_verify_password_incorrect():
    """verify_password should return False for an incorrect password."""
    h = get_password_hash(TEST_PASSWORD)
    assert verify_password("WrongPassword1!", h) is False


def test_verify_password_empty():
    """verify_password should return False for an empty password."""
    h = get_password_hash(TEST_PASSWORD)
    assert verify_password("", h) is False


def test_password_hash_handles_unicode():
    """Password hashing should work with unicode characters."""
    h = get_password_hash("Pässwörd1!")
    assert verify_password("Pässwörd1!", h) is True


def test_bcrypt_used_directly():
    """Verify that bcrypt is used directly (not through passlib)."""
    password = "DirectBcrypt1!"  # NOSONAR — test credential, not a real password
    h = get_password_hash(password)
    # Verify using raw bcrypt (proving we use bcrypt directly)
    assert bcrypt.checkpw(password.encode("utf-8"), h.encode("utf-8"))


# ---------------------------------------------------------------------------
# Token hashing (SHA-256)
# ---------------------------------------------------------------------------

def test_hash_token_deterministic():
    """hash_token should be deterministic for the same input."""
    t = "some-refresh-token-value"
    assert hash_token(t) == hash_token(t)


def test_hash_token_different_inputs():
    """Different tokens should produce different hashes."""
    assert hash_token("token-a") != hash_token("token-b")


def test_hash_token_is_sha256():
    """hash_token should produce a 64-character hex string (SHA-256)."""
    h = hash_token("test-token")
    assert len(h) == 64
    assert all(c in "0123456789abcdef" for c in h)


# ---------------------------------------------------------------------------
# JWT creation and validation
# ---------------------------------------------------------------------------

def test_create_access_token():
    """create_access_token should produce a decodable JWT with correct claims."""
    token = create_access_token({"sub": "user-123"})
    payload = decode_token(token)
    assert payload["sub"] == "user-123"
    assert payload["type"] == "access"
    assert "exp" in payload


def test_create_refresh_token():
    """create_refresh_token should produce a JWT with type=refresh."""
    token = create_refresh_token({"sub": "user-123"})
    payload = decode_token(token)
    assert payload["sub"] == "user-123"
    assert payload["type"] == "refresh"


def test_access_token_expires():
    """Access tokens should have an expiry in the future."""
    token = create_access_token({"sub": "user-123"})
    payload = decode_token(token)
    exp = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
    assert exp > datetime.now(timezone.utc)


def test_access_token_custom_expiry():
    """create_access_token should respect custom expiry delta."""
    token = create_access_token(
        {"sub": "user-123"},
        expires_delta=timedelta(minutes=1),
    )
    payload = decode_token(token)
    exp = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
    # Should expire within ~1 minute, not 15
    diff = exp - datetime.now(timezone.utc)
    assert diff.total_seconds() < 120


def test_decode_invalid_token_raises():
    """decode_token should raise JWTError for invalid tokens."""
    with pytest.raises(JWTError):
        decode_token("not-a-jwt")


def test_decode_wrong_secret_raises():
    """decode_token should reject tokens signed with a different secret."""
    from jose import JWTError

    token = jwt.encode(
        {"sub": "user-123", "type": "access", "exp": datetime.now(timezone.utc) + timedelta(hours=1)},
        "different-secret",
        algorithm=settings.JWT_ALGORITHM,
    )
    with pytest.raises(JWTError):
        decode_token(token)


def test_decode_expired_token_raises():
    """decode_token should reject expired tokens."""
    from jose import JWTError

    token = jwt.encode(
        {"sub": "user-123", "type": "access", "exp": datetime.now(timezone.utc) - timedelta(hours=1)},
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )
    with pytest.raises(JWTError):
        decode_token(token)


def test_jwt_algorithm_is_hs256():
    """JWT should use HS256 algorithm as configured."""
    assert settings.JWT_ALGORITHM == "HS256"
