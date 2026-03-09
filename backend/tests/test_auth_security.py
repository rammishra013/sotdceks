"""
Security tests for authentication endpoints and JWT handling.

Tests cover:
- Missing/invalid/expired/wrong-type JWT tokens
- Protected endpoint access without credentials
- Token payload validation (missing sub, wrong type)
- Login with invalid credentials
- Registration input validation
"""

import pytest

from httpx import AsyncClient

URL_ME = "/api/v1/auth/me"
URL_LOGIN = "/api/v1/auth/login"
URL_REGISTER = "/api/v1/auth/register"
TEST_EMAIL = "newreg@example.com"  # unique email used in registration tests
TEST_NAME = "Test User"

pytestmark = pytest.mark.asyncio(loop_scope="session")


# ---------------------------------------------------------------------------
# Health endpoint (public) — baseline sanity check
# ---------------------------------------------------------------------------

async def test_health_endpoint(client: AsyncClient):
    """Health check should be publicly accessible."""
    resp = await client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"


# ---------------------------------------------------------------------------
# Protected endpoints — authentication required
# ---------------------------------------------------------------------------

PROTECTED_ENDPOINTS = [
    ("GET", URL_ME),
    ("GET", "/api/v1/auth/sessions"),
    ("POST", "/api/v1/auth/logout"),
    ("PUT", "/api/v1/auth/change-password"),
    ("GET", "/api/v1/equipment/"),
    ("GET", "/api/v1/data/overview"),
    ("GET", "/api/v1/analysis/history"),
    ("GET", "/api/v1/notifications"),
    ("GET", "/api/v1/preferences"),
    ("GET", "/api/v1/search?q=test"),
]


@pytest.mark.parametrize("method,path", PROTECTED_ENDPOINTS)
async def test_protected_endpoint_requires_auth(client: AsyncClient, method: str, path: str):
    """Protected endpoints must return 401 when no token is provided."""
    resp = await client.request(method, path)
    assert resp.status_code in (401, 403), f"{method} {path} returned {resp.status_code}"


@pytest.mark.parametrize("method,path", PROTECTED_ENDPOINTS)
async def test_protected_endpoint_rejects_expired_token(
    client: AsyncClient, expired_token: str, method: str, path: str
):
    """Expired tokens should be rejected with 401."""
    resp = await client.request(
        method, path, headers={"Authorization": f"Bearer {expired_token}"}
    )
    assert resp.status_code == 401, f"{method} {path} accepted expired token"


@pytest.mark.parametrize("method,path", PROTECTED_ENDPOINTS)
async def test_protected_endpoint_rejects_wrong_secret(
    client: AsyncClient, wrong_secret_token: str, method: str, path: str
):
    """Tokens signed with the wrong secret should be rejected."""
    resp = await client.request(
        method, path, headers={"Authorization": f"Bearer {wrong_secret_token}"}
    )
    assert resp.status_code == 401, f"{method} {path} accepted wrong-secret token"


async def test_reject_refresh_token_as_access(client: AsyncClient, refresh_type_token: str):
    """A refresh token should not be accepted where an access token is required."""
    resp = await client.get(
        URL_ME,
        headers={"Authorization": f"Bearer {refresh_type_token}"},
    )
    assert resp.status_code == 401


async def test_reject_token_without_sub(client: AsyncClient, no_sub_token: str):
    """A token missing the 'sub' claim should be rejected."""
    resp = await client.get(
        URL_ME,
        headers={"Authorization": f"Bearer {no_sub_token}"},
    )
    assert resp.status_code == 401


async def test_reject_malformed_bearer(client: AsyncClient):
    """A malformed Authorization header should be rejected."""
    resp = await client.get(
        URL_ME,
        headers={"Authorization": "Bearer not-a-jwt-at-all"},
    )
    assert resp.status_code == 401


async def test_reject_empty_bearer(client: AsyncClient):
    """An empty Bearer value should be rejected."""
    resp = await client.get(
        URL_ME,
        headers={"Authorization": "Bearer "},
    )
    assert resp.status_code in (401, 422)


async def test_reject_non_bearer_scheme(client: AsyncClient):
    """A non-Bearer auth scheme should be rejected."""
    resp = await client.get(
        URL_ME,
        headers={"Authorization": "Basic dXNlcjpwYXNz"},
    )
    assert resp.status_code in (401, 403)


# ---------------------------------------------------------------------------
# Login endpoint — input validation
# ---------------------------------------------------------------------------

async def test_login_missing_fields(client: AsyncClient):
    """Login with missing email/password should return 422."""
    resp = await client.post(URL_LOGIN, json={})
    assert resp.status_code == 422


async def test_login_invalid_email_format(client: AsyncClient):
    """Login with a non-email string should return 422."""
    resp = await client.post(
        URL_LOGIN,
        json={"email": "not-an-email", "password": "Test@1234"},  # NOSONAR — test credential
    )
    assert resp.status_code == 422


async def test_login_wrong_credentials(client: AsyncClient):
    """Login with wrong credentials should return 401."""
    resp = await client.post(
        URL_LOGIN,
        json={"email": "nonexistent@example.com", "password": "WrongPass!1"},  # NOSONAR — test credential
    )
    assert resp.status_code == 401


async def test_login_empty_password(client: AsyncClient):
    """Login with empty password should be rejected."""
    resp = await client.post(
        URL_LOGIN,
        json={"email": "test@test.com", "password": ""},  # NOSONAR — test credential
    )
    assert resp.status_code in (401, 422)


# ---------------------------------------------------------------------------
# Registration — password complexity validation
# ---------------------------------------------------------------------------

async def test_register_weak_password_no_uppercase(client: AsyncClient):
    """Registration with a password missing uppercase should fail validation."""
    resp = await client.post(
        URL_REGISTER,
        json={"email": TEST_EMAIL, "password": "weak1234!", "full_name": TEST_NAME},  # NOSONAR — test credential
    )
    assert resp.status_code == 422


async def test_register_weak_password_no_digit(client: AsyncClient):
    """Registration with a password missing digits should fail validation."""
    resp = await client.post(
        URL_REGISTER,
        json={"email": TEST_EMAIL, "password": "WeakPass!", "full_name": TEST_NAME},  # NOSONAR — test credential
    )
    assert resp.status_code == 422


async def test_register_weak_password_no_special(client: AsyncClient):
    """Registration with a password missing special chars should fail validation."""
    resp = await client.post(
        URL_REGISTER,
        json={"email": TEST_EMAIL, "password": "WeakPass1", "full_name": TEST_NAME},  # NOSONAR — test credential
    )
    assert resp.status_code == 422


async def test_register_password_too_short(client: AsyncClient):
    """Registration with a < 8 char password should fail."""
    resp = await client.post(
        URL_REGISTER,
        json={"email": TEST_EMAIL, "password": "Sh0rt!", "full_name": TEST_NAME},  # NOSONAR — test credential
    )
    assert resp.status_code == 422


async def test_register_missing_email(client: AsyncClient):
    """Registration without email should fail."""
    resp = await client.post(
        URL_REGISTER,
        json={"password": "ValidPass1!", "full_name": TEST_NAME},  # NOSONAR — test credential
    )
    assert resp.status_code == 422


async def test_register_missing_name(client: AsyncClient):
    """Registration without full_name should fail."""
    resp = await client.post(
        URL_REGISTER,
        json={"email": "test@example.com", "password": "ValidPass1!"},  # NOSONAR — test credential
    )
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# Token refresh — invalid tokens
# ---------------------------------------------------------------------------

async def test_refresh_with_invalid_token(client: AsyncClient):
    """Refresh with a garbage token should return 401."""
    resp = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": "not-a-valid-token"},
    )
    assert resp.status_code == 401


async def test_refresh_missing_token(client: AsyncClient):
    """Refresh without a token should return 422."""
    resp = await client.post("/api/v1/auth/refresh", json={})
    assert resp.status_code == 422
