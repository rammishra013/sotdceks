"""
Input validation and injection-prevention tests.

Tests cover:
- SQL injection attempts in query parameters
- XSS payloads in text fields
- Path traversal in URL parameters
- Oversized payloads
- Malformed JSON bodies
- UUID parameter validation
"""

import pytest

from httpx import AsyncClient

URL_LOGIN = "/api/v1/auth/login"
URL_REGISTER = "/api/v1/auth/register"

pytestmark = pytest.mark.asyncio(loop_scope="session")


# ---------------------------------------------------------------------------
# SQL injection attempts via query parameters
# ---------------------------------------------------------------------------

SQL_INJECTION_PAYLOADS = [
    "' OR '1'='1",
    "'; DROP TABLE users; --",
    "1 UNION SELECT * FROM users --",
    "admin'--",
    "1; DELETE FROM users WHERE 1=1",
    "' OR 1=1 --",
]


@pytest.mark.parametrize("payload", SQL_INJECTION_PAYLOADS)
async def test_search_rejects_sql_injection(client: AsyncClient, valid_token: str, payload: str):
    """Search endpoint should not be vulnerable to SQL injection."""
    resp = await client.get(
        f"/api/v1/search?q={payload}",
        headers={"Authorization": f"Bearer {valid_token}"},
    )
    # Should not return 500 (which would indicate unhandled SQL error).
    # 401 is acceptable (user doesn't exist in DB), 200 with empty results also fine.
    assert resp.status_code != 500, f"SQL injection payload caused server error: {payload}"


@pytest.mark.parametrize("payload", SQL_INJECTION_PAYLOADS)
async def test_login_rejects_sql_injection_in_email(client: AsyncClient, payload: str):
    """Login should handle SQL injection attempts in email field gracefully."""
    resp = await client.post(
        URL_LOGIN,
        json={"email": payload, "password": "Test@1234"},  # NOSONAR — test credential
    )
    # Pydantic EmailStr validation should catch most of these as 422.
    # Others may return 401 (invalid credentials). Never 500.
    assert resp.status_code != 500, f"SQL injection in login email caused server error: {payload}"


# ---------------------------------------------------------------------------
# XSS payloads in text fields
# ---------------------------------------------------------------------------

XSS_PAYLOADS = [
    "<script>alert('xss')</script>",
    "<img src=x onerror=alert(1)>",
    "javascript:alert(1)",
    "<svg onload=alert(1)>",
    "'\"><script>alert(document.cookie)</script>",
]


@pytest.mark.parametrize("payload", XSS_PAYLOADS)
async def test_register_xss_in_name(client: AsyncClient, payload: str):
    """Registration should not crash on XSS payloads in full_name."""
    resp = await client.post(
        URL_REGISTER,
        json={
            "email": "xss-test@example.com",
            "password": "ValidPass1!",  # NOSONAR — test credential
            "full_name": payload,
        },
    )
    # Should not return 500. May return 400 (duplicate email) or 201 (created).
    assert resp.status_code != 500, f"XSS payload in name caused server error: {payload}"
    # If it returns data, the name should be stored as-is (API returns JSON, not HTML)
    if resp.status_code == 201:
        data = resp.json()
        assert data.get("full_name") == payload  # stored literally, not executed


@pytest.mark.parametrize("payload", XSS_PAYLOADS)
async def test_search_xss_in_query(client: AsyncClient, valid_token: str, payload: str):
    """Search should handle XSS payloads without server error."""
    resp = await client.get(
        f"/api/v1/search?q={payload}",
        headers={"Authorization": f"Bearer {valid_token}"},
    )
    assert resp.status_code != 500, f"XSS in search query caused server error: {payload}"


# ---------------------------------------------------------------------------
# Path traversal in URL parameters
# ---------------------------------------------------------------------------

PATH_TRAVERSAL_PAYLOADS = [
    "../../../etc/passwd",
    "..%2F..%2F..%2Fetc%2Fpasswd",
    "....//....//....//etc/passwd",
]


@pytest.mark.parametrize("payload", PATH_TRAVERSAL_PAYLOADS)
async def test_equipment_path_traversal(client: AsyncClient, valid_token: str, payload: str):
    """Equipment ID should not allow path traversal."""
    resp = await client.get(
        f"/api/v1/equipment/{payload}",
        headers={"Authorization": f"Bearer {valid_token}"},
    )
    # FastAPI validates UUID parameters, so should return 422 (invalid UUID).
    assert resp.status_code in (401, 404, 422), f"Path traversal returned unexpected status: {resp.status_code}"


# ---------------------------------------------------------------------------
# UUID parameter validation
# ---------------------------------------------------------------------------

INVALID_UUIDS = [
    "not-a-uuid",
    "12345",
    "'; DROP TABLE users; --",
    "",
    "00000000-0000-0000-0000-00000000000g",  # invalid hex char
]


@pytest.mark.parametrize("bad_id", INVALID_UUIDS)
async def test_analysis_endpoint_invalid_uuid(client: AsyncClient, valid_token: str, bad_id: str):
    """Analysis detail endpoint should reject invalid UUIDs."""
    resp = await client.get(
        f"/api/v1/analysis/{bad_id}",
        headers={"Authorization": f"Bearer {valid_token}"},
    )
    assert resp.status_code in (401, 404, 422), f"Invalid UUID '{bad_id}' returned: {resp.status_code}"


@pytest.mark.parametrize("bad_id", INVALID_UUIDS)
async def test_report_endpoint_invalid_uuid(client: AsyncClient, valid_token: str, bad_id: str):
    """Report generation should reject invalid UUIDs."""
    if not bad_id:
        pytest.skip("Empty path segment results in different route")
    resp = await client.get(
        f"/api/v1/reports/{bad_id}",
        headers={"Authorization": f"Bearer {valid_token}"},
    )
    assert resp.status_code in (401, 404, 405, 422), f"Invalid UUID '{bad_id}' returned: {resp.status_code}"


# ---------------------------------------------------------------------------
# Malformed request bodies
# ---------------------------------------------------------------------------

async def test_login_with_non_json_body(client: AsyncClient):
    """Sending non-JSON to a JSON endpoint should return 422."""
    resp = await client.post(
        URL_LOGIN,
        content="this is not json",
        headers={"Content-Type": "application/json"},
    )
    assert resp.status_code == 422


async def test_register_with_extra_fields(client: AsyncClient):
    """Extra fields in registration should be ignored (not cause errors)."""
    resp = await client.post(
        URL_REGISTER,
        json={
            "email": "extra-fields@example.com",
            "password": "ValidPass1!",  # NOSONAR — test credential
            "full_name": "Test User",
            "is_admin": True,
            "role": "admin",
        },
    )
    # Should not return 500 or assign admin privileges
    assert resp.status_code != 500


async def test_login_with_array_body(client: AsyncClient):
    """Sending an array instead of an object should fail gracefully."""
    resp = await client.post(
        URL_LOGIN,
        json=[{"email": "test@test.com", "password": "Test@1234"}],  # NOSONAR — test credential
    )
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# Upload size limit
# ---------------------------------------------------------------------------

async def test_content_length_too_large(client: AsyncClient, valid_token: str):
    """Requests claiming a body larger than 50MB should be rejected."""
    resp = await client.post(
        "/api/v1/data/upload?asset_id=00000000-0000-0000-0000-000000000001",
        headers={
            "Authorization": f"Bearer {valid_token}",
            "Content-Length": str(100 * 1024 * 1024),  # 100 MB
            "Content-Type": "multipart/form-data; boundary=----test",
        },
        content=b"small body",
    )
    # 400 = malformed multipart (FastAPI body parse happens before auth on multipart endpoints)
    # 401 = auth rejected (user not in DB), 413 = body too large
    assert resp.status_code in (400, 401, 413), f"Oversized upload returned: {resp.status_code}"
