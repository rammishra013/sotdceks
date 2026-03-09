"""
Tests for security headers and CORS configuration.

Tests cover:
- OWASP security headers on all responses
- CORS allows configured origin
- CORS blocks unauthorized origins
- Request ID middleware
"""

import pytest

from httpx import AsyncClient

URL_HEALTH = "/health"
URL_LOGIN = "/api/v1/auth/login"
ALLOWED_ORIGIN = "http://localhost:3000"

pytestmark = pytest.mark.asyncio(loop_scope="session")


# ---------------------------------------------------------------------------
# Security headers
# ---------------------------------------------------------------------------

async def test_security_headers_present(client: AsyncClient):
    """All OWASP-recommended security headers should be set on responses."""
    resp = await client.get(URL_HEALTH)
    assert resp.status_code == 200

    headers = resp.headers
    assert headers.get("x-content-type-options") == "nosniff"
    assert headers.get("x-frame-options") == "DENY"
    assert headers.get("x-xss-protection") == "0"
    assert "strict-origin" in headers.get("referrer-policy", "")
    assert headers.get("cache-control") == "no-store"
    assert headers.get("pragma") == "no-cache"


async def test_permissions_policy_header(client: AsyncClient):
    """Permissions-Policy should restrict sensitive browser APIs."""
    resp = await client.get(URL_HEALTH)
    pp = resp.headers.get("permissions-policy", "")
    assert "camera=()" in pp
    assert "microphone=()" in pp
    assert "geolocation=()" in pp


async def test_security_headers_on_error_responses(client: AsyncClient):
    """Security headers should be present even on 404 responses."""
    resp = await client.get("/api/v1/nonexistent-path")
    assert resp.headers.get("x-content-type-options") == "nosniff"
    assert resp.headers.get("x-frame-options") == "DENY"


async def test_security_headers_on_api_endpoints(client: AsyncClient):
    """Security headers should be present on API error responses too."""
    resp = await client.get("/api/v1/auth/me")
    assert resp.headers.get("x-content-type-options") == "nosniff"
    assert resp.headers.get("x-frame-options") == "DENY"


# ---------------------------------------------------------------------------
# CORS
# ---------------------------------------------------------------------------

async def test_cors_allows_configured_origin(client: AsyncClient):
    """CORS should allow the configured localhost:3000 origin."""
    resp = await client.options(
        URL_LOGIN,
        headers={
            "Origin": ALLOWED_ORIGIN,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Authorization, Content-Type",
        },
    )
    assert resp.headers.get("access-control-allow-origin") == ALLOWED_ORIGIN


async def test_cors_blocks_unauthorized_origin(client: AsyncClient):
    """CORS should not set allow-origin header for unauthorized origins."""
    resp = await client.options(
        URL_LOGIN,
        headers={
            "Origin": "https://evil-site.com",
            "Access-Control-Request-Method": "POST",
        },
    )
    allow_origin = resp.headers.get("access-control-allow-origin")
    assert allow_origin != "https://evil-site.com", "CORS allowed an unauthorized origin"


async def test_cors_allows_credentials(client: AsyncClient):
    """CORS should allow credentials for the configured origin."""
    resp = await client.options(
        URL_LOGIN,
        headers={
            "Origin": ALLOWED_ORIGIN,
            "Access-Control-Request-Method": "POST",
        },
    )
    assert resp.headers.get("access-control-allow-credentials") == "true"


# ---------------------------------------------------------------------------
# Request ID
# ---------------------------------------------------------------------------

async def test_request_id_header_returned(client: AsyncClient):
    """Every response should include an X-Request-ID header."""
    resp = await client.get(URL_HEALTH)
    assert "x-request-id" in resp.headers


async def test_request_id_echoed_back(client: AsyncClient):
    """If a client sends X-Request-ID, the server should echo it back."""
    resp = await client.get(
        URL_HEALTH,
        headers={"X-Request-ID": "test-req-123"},
    )
    assert resp.headers.get("x-request-id") == "test-req-123"


# ---------------------------------------------------------------------------
# Sensitive data exposure prevention
# ---------------------------------------------------------------------------

async def test_login_response_does_not_leak_password(client: AsyncClient):
    """Login response should never contain password or password_hash."""
    resp = await client.post(
        URL_LOGIN,
        json={"email": "test@test.com", "password": "Test@1234"},  # NOSONAR — test credential
    )
    body = resp.text
    assert "password_hash" not in body
    assert "Test@1234" not in body


async def test_user_response_does_not_contain_hash(client: AsyncClient):
    """Registration response should never expose password_hash."""
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "no-leak-test@example.com",
            "password": "ValidPass1!",  # NOSONAR — test credential
            "full_name": "Leak Test",
        },
    )
    if resp.status_code in (201, 400):
        body = resp.text
        assert "password_hash" not in body
        assert "$2b$" not in body  # bcrypt hash prefix


async def test_error_responses_no_stack_trace(client: AsyncClient):
    """Error responses should not contain Python stack traces."""
    resp = await client.get("/api/v1/auth/me")
    body = resp.text
    assert "Traceback" not in body
    assert "File \"/" not in body
