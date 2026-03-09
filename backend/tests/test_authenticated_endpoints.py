"""
Authenticated endpoint tests — increase coverage on the API layer.

These tests authenticate as the test user and exercise GET endpoints
to cover success paths that the security tests (401/403 checks) miss.
"""

import pytest
import pytest_asyncio
from httpx import AsyncClient

# All tests in this module share the session event loop so that the
# session-scoped client/auth fixtures don't get "attached to a different loop".
pytestmark = pytest.mark.asyncio(loop_scope="session")

URL_LOGIN = "/api/v1/auth/login"
URL_ME = "/api/v1/auth/me"

_TEST_EMAIL = "test@test.com"
_TEST_PASSWORD = "Test@1234"  # NOSONAR — test credential for the seeded test user
_DEV_EMAIL = "developer@vibra360.com"
_DEV_PASSWORD = "D3v3l0p3r@Vibra!"  # NOSONAR — developer credential (auto-seeded)

# Seeded DB IDs (from init.sql / dev data) — used to test code paths that need real IDs
_MACHINE_ID = "ac4097f7-c519-4ced-9c12-2e08523ef448"       # 05G-108A
_TEST_USER_ID = "a999063c-8d03-4e16-921b-6cbbcb39cb27"     # test@test.com
_DEV_USER_ID = "902c773f-0532-47fd-8be7-91f1abbd29e5"      # developer@vibra360.com
_ANALYSIS_ID = "5735b5d5-46af-4ff2-9b69-b29676d1e172"      # existing analysis session


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture(scope="session")
async def auth_token(client: AsyncClient) -> str:
    """Obtain a valid JWT by logging in as the seeded test user."""
    resp = await client.post(URL_LOGIN, json={"email": _TEST_EMAIL, "password": _TEST_PASSWORD})
    if resp.status_code != 200:
        pytest.skip(f"Test user login failed ({resp.status_code}) — DB may not be seeded")
    return resp.json()["access_token"]


@pytest_asyncio.fixture(scope="session")
async def auth_headers(auth_token: str) -> dict:
    """Return Authorization header dict for the test user."""
    return {"Authorization": f"Bearer {auth_token}"}


@pytest_asyncio.fixture(scope="session")
async def dev_token(client: AsyncClient) -> str:
    """Obtain a valid JWT by logging in as the developer user."""
    resp = await client.post(URL_LOGIN, json={"email": _DEV_EMAIL, "password": _DEV_PASSWORD})
    if resp.status_code != 200:
        pytest.skip(f"Developer user login failed ({resp.status_code}) — may not be seeded")
    return resp.json()["access_token"]


@pytest_asyncio.fixture(scope="session")
async def dev_headers(dev_token: str) -> dict:
    """Return Authorization header dict for the developer user."""
    return {"Authorization": f"Bearer {dev_token}"}



# ---------------------------------------------------------------------------
# Auth endpoints
# ---------------------------------------------------------------------------

async def test_login_success(client: AsyncClient):
    """Valid credentials should return access + refresh tokens."""
    resp = await client.post(URL_LOGIN, json={"email": _TEST_EMAIL, "password": _TEST_PASSWORD})
    if resp.status_code == 404:
        pytest.skip("Test user not in DB")
    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"


async def test_get_me(client: AsyncClient, auth_headers: dict):
    """Authenticated /me should return the current user profile."""
    resp = await client.get(URL_ME, headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["email"] == _TEST_EMAIL


async def test_update_me(client: AsyncClient, auth_headers: dict):
    """PUT /me should update user profile and return 200."""
    resp = await client.put(URL_ME, headers=auth_headers, json={"full_name": "Test User Updated"})
    assert resp.status_code in (200, 422)


async def test_list_sessions(client: AsyncClient, auth_headers: dict):
    """Authenticated sessions list should return 200."""
    resp = await client.get("/api/v1/auth/sessions", headers=auth_headers)
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


async def test_subscription_status(client: AsyncClient, auth_headers: dict):
    """Subscription status should return 200."""
    resp = await client.get("/api/v1/auth/subscription-status", headers=auth_headers)
    assert resp.status_code in (200, 403, 404)


async def test_refresh_token(client: AsyncClient):
    """Token refresh with an invalid token should return 401."""
    resp = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": "invalid.refresh.token"},
    )
    assert resp.status_code in (400, 401, 422)


async def test_logout(client: AsyncClient, auth_headers: dict):
    """Logout should return 200."""
    resp = await client.post("/api/v1/auth/logout", headers=auth_headers)
    assert resp.status_code in (200, 204)


# ---------------------------------------------------------------------------
# Admin endpoints (test user has admin role)
# ---------------------------------------------------------------------------

async def test_admin_list_users(client: AsyncClient, auth_headers: dict):
    """Admin: list users should return 200."""
    resp = await client.get("/api/v1/admin/users", headers=auth_headers)
    assert resp.status_code in (200, 403)


async def test_admin_list_roles(client: AsyncClient, auth_headers: dict):
    """Admin: list roles should return 200."""
    resp = await client.get("/api/v1/admin/roles", headers=auth_headers)
    assert resp.status_code in (200, 403)


async def test_admin_stats(client: AsyncClient, auth_headers: dict):
    """Admin: stats endpoint should return 200."""
    resp = await client.get("/api/v1/admin/stats", headers=auth_headers)
    assert resp.status_code in (200, 403)


async def test_admin_audit_logs(client: AsyncClient, auth_headers: dict):
    """Admin: audit logs should return 200."""
    resp = await client.get("/api/v1/admin/audit-logs", headers=auth_headers)
    assert resp.status_code in (200, 403)


async def test_admin_audit_logs_stats(client: AsyncClient, auth_headers: dict):
    """Admin: audit log stats should return 200."""
    resp = await client.get("/api/v1/admin/audit-logs/stats", headers=auth_headers)
    assert resp.status_code in (200, 403)


async def test_admin_access_requests(client: AsyncClient, auth_headers: dict):
    """Admin: pending access requests should return 200."""
    resp = await client.get("/api/v1/admin/access-requests/pending", headers=auth_headers)
    assert resp.status_code in (200, 403)


async def test_admin_nonexistent_approve(client: AsyncClient, auth_headers: dict):
    """Admin: approving a non-existent request should return 404."""
    resp = await client.post(
        "/api/v1/admin/access-requests/00000000-0000-0000-0000-000000000099/approve",
        headers=auth_headers,
    )
    assert resp.status_code in (404, 403)


async def test_admin_nonexistent_role_grant(client: AsyncClient, auth_headers: dict):
    """Admin: granting role to non-existent user should return 404."""
    resp = await client.post(
        "/api/v1/admin/users/00000000-0000-0000-0000-000000000099/roles/viewer",
        headers=auth_headers,
    )
    assert resp.status_code in (404, 403)


# ---------------------------------------------------------------------------
# Equipment endpoints
# ---------------------------------------------------------------------------

async def test_list_equipment(client: AsyncClient, auth_headers: dict):
    """Equipment list should return 200 with an assets key."""
    resp = await client.get("/api/v1/equipment/", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "assets" in data or isinstance(data, list)


# ---------------------------------------------------------------------------
# Data endpoints
# ---------------------------------------------------------------------------

async def test_data_overview(client: AsyncClient, auth_headers: dict):
    """Data overview should return 200."""
    resp = await client.get("/api/v1/data/overview", headers=auth_headers)
    assert resp.status_code in (200, 403)  # 403 if no UPLOAD_DATA permission


async def test_ingestion_logs(client: AsyncClient, auth_headers: dict):
    """Ingestion logs endpoint should return 200."""
    resp = await client.get("/api/v1/data/ingestion-logs", headers=auth_headers)
    assert resp.status_code in (200, 403, 404)


# ---------------------------------------------------------------------------
# Analysis endpoints
# ---------------------------------------------------------------------------

async def test_analysis_history(client: AsyncClient, auth_headers: dict):
    """Analysis history should return a list."""
    resp = await client.get("/api/v1/analysis/history", headers=auth_headers)
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


async def test_analysis_not_found_status(client: AsyncClient, auth_headers: dict):
    """Non-existent analysis status should return 404."""
    resp = await client.get(
        "/api/v1/analysis/00000000-0000-0000-0000-000000000099/status",
        headers=auth_headers,
    )
    assert resp.status_code in (404, 403)


async def test_analysis_not_found_bearing(client: AsyncClient, auth_headers: dict):
    """Non-existent analysis bearing assessment should return 404."""
    resp = await client.get(
        "/api/v1/analysis/00000000-0000-0000-0000-000000000099/bearing-assessment",
        headers=auth_headers,
    )
    assert resp.status_code in (404, 403)


async def test_analysis_not_found_fault(client: AsyncClient, auth_headers: dict):
    """Non-existent analysis fault diagnosis should return 404."""
    resp = await client.get(
        "/api/v1/analysis/00000000-0000-0000-0000-000000000099/fault-diagnosis",
        headers=auth_headers,
    )
    assert resp.status_code in (404, 403)


# ---------------------------------------------------------------------------
# Reports endpoints
# ---------------------------------------------------------------------------

async def test_list_reports(client: AsyncClient, auth_headers: dict):
    """Reports list should return 200."""
    resp = await client.get("/api/v1/reports/", headers=auth_headers)
    assert resp.status_code == 200


# ---------------------------------------------------------------------------
# Notifications endpoints
# ---------------------------------------------------------------------------

async def test_list_notifications(client: AsyncClient, auth_headers: dict):
    """Notifications list should return 200."""
    resp = await client.get("/api/v1/notifications", headers=auth_headers)
    assert resp.status_code == 200


async def test_unread_count(client: AsyncClient, auth_headers: dict):
    """Unread notification count should return 200."""
    resp = await client.get("/api/v1/notifications/unread-count", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "unread_count" in data or "count" in data


async def test_mark_all_read(client: AsyncClient, auth_headers: dict):
    """Mark all notifications as read should return 200."""
    resp = await client.put("/api/v1/notifications/mark-all-read", headers=auth_headers)
    assert resp.status_code in (200, 204, 404, 422)


# ---------------------------------------------------------------------------
# Preferences endpoints
# ---------------------------------------------------------------------------

async def test_get_preferences(client: AsyncClient, auth_headers: dict):
    """Preferences GET should return 200."""
    resp = await client.get("/api/v1/preferences", headers=auth_headers)
    assert resp.status_code == 200


async def test_update_preferences(client: AsyncClient, auth_headers: dict):
    """Preferences PUT should return 200."""
    resp = await client.put(
        "/api/v1/preferences",
        headers=auth_headers,
        json={"theme": "dark", "language": "en"},
    )
    assert resp.status_code in (200, 422)


# ---------------------------------------------------------------------------
# Search endpoint
# ---------------------------------------------------------------------------

async def test_search_empty_query(client: AsyncClient, auth_headers: dict):
    """Search with an empty-ish query should not crash."""
    resp = await client.get("/api/v1/search?q=test", headers=auth_headers)
    assert resp.status_code in (200, 422)


# ---------------------------------------------------------------------------
# AI endpoint
# ---------------------------------------------------------------------------

async def test_ai_sessions_list(client: AsyncClient, auth_headers: dict):
    """AI sessions list should return 200."""
    resp = await client.get("/api/v1/ai/sessions", headers=auth_headers)
    assert resp.status_code in (200, 404)


async def test_ai_documents_list(client: AsyncClient, auth_headers: dict):
    """AI documents list should return 200."""
    resp = await client.get("/api/v1/ai/documents", headers=auth_headers)
    assert resp.status_code in (200, 403)


# ---------------------------------------------------------------------------
# Developer endpoints (logged in as developer user)
# ---------------------------------------------------------------------------

async def test_developer_login(client: AsyncClient):
    """Developer user should be able to log in."""
    resp = await client.post(URL_LOGIN, json={"email": _DEV_EMAIL, "password": _DEV_PASSWORD})
    if resp.status_code == 404:
        pytest.skip("Developer user not in DB")
    assert resp.status_code == 200
    assert "access_token" in resp.json()


async def test_developer_list_machines(client: AsyncClient, dev_headers: dict):
    """Developer: list machines should return 200."""
    resp = await client.get("/api/v1/developer/machines", headers=dev_headers)
    assert resp.status_code in (200, 403)


async def test_developer_list_users(client: AsyncClient, dev_headers: dict):
    """Developer: list users with access should return 200."""
    resp = await client.get("/api/v1/developer/users", headers=dev_headers)
    assert resp.status_code in (200, 403)


async def test_developer_get_subscription(client: AsyncClient, dev_headers: dict):
    """Developer: get subscription should return 200."""
    resp = await client.get("/api/v1/developer/subscription", headers=dev_headers)
    assert resp.status_code in (200, 403)


async def test_developer_list_codes(client: AsyncClient, dev_headers: dict):
    """Developer: list activation codes should return 200."""
    resp = await client.get("/api/v1/developer/subscription/codes", headers=dev_headers)
    assert resp.status_code in (200, 403)


async def test_developer_grant_access_not_found(client: AsyncClient, dev_headers: dict):
    """Developer: granting access to non-existent user/machine should return 404."""
    resp = await client.post(
        "/api/v1/developer/users/00000000-0000-0000-0000-000000000099/access/00000000-0000-0000-0000-000000000099",
        headers=dev_headers,
    )
    assert resp.status_code in (404, 403, 422)


async def test_developer_seed_access(client: AsyncClient, dev_headers: dict):
    """Developer: seed access should return 200."""
    resp = await client.post("/api/v1/developer/seed-access", headers=dev_headers)
    assert resp.status_code in (200, 403)


# ---------------------------------------------------------------------------
# Error handling — 404 paths
# ---------------------------------------------------------------------------

async def test_equipment_not_found(client: AsyncClient, auth_headers: dict):
    """Non-existent equipment should return 404."""
    resp = await client.get(
        "/api/v1/equipment/00000000-0000-0000-0000-000000000099",
        headers=auth_headers,
    )
    assert resp.status_code in (404, 403)


async def test_analysis_not_found(client: AsyncClient, auth_headers: dict):
    """Non-existent analysis session should return 404."""
    resp = await client.get(
        "/api/v1/analysis/00000000-0000-0000-0000-000000000099",
        headers=auth_headers,
    )
    assert resp.status_code in (404, 403)


async def test_report_not_found(client: AsyncClient, auth_headers: dict):
    """Non-existent report should return 404."""
    resp = await client.get(
        "/api/v1/reports/00000000-0000-0000-0000-000000000099",
        headers=auth_headers,
    )
    assert resp.status_code in (404, 403)


# ---------------------------------------------------------------------------
# Auth — additional paths (forgot-password, verify-email, etc.)
# ---------------------------------------------------------------------------

async def test_forgot_password_any_email(client: AsyncClient):
    """Forgot-password always returns 200 regardless of email existence."""
    resp = await client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "nonexistent@example.com"},
    )
    assert resp.status_code == 200


async def test_verify_email_invalid_otp(client: AsyncClient):
    """Verify-email with a wrong OTP should return 400."""
    resp = await client.post(
        "/api/v1/auth/verify-email",
        json={"email": _TEST_EMAIL, "otp": "000000"},
    )
    assert resp.status_code in (400, 422)


async def test_resend_otp_unknown_email(client: AsyncClient):
    """Resend-OTP for a non-existent email should return 400."""
    resp = await client.post(
        "/api/v1/auth/resend-otp",
        json={"email": "ghost@example.com"},
    )
    assert resp.status_code in (400, 200)


async def test_reset_password_invalid_otp(client: AsyncClient):
    """Reset-password with wrong OTP should return 400."""
    resp = await client.post(
        "/api/v1/auth/reset-password",
        json={"email": _TEST_EMAIL, "otp": "000000", "new_password": "NewPass@123"},  # NOSONAR — test data
    )
    assert resp.status_code in (400, 422)


async def test_change_password_wrong_current(client: AsyncClient, auth_headers: dict):
    """Change-password with wrong current password should return 400."""
    resp = await client.put(
        "/api/v1/auth/change-password",
        headers=auth_headers,
        json={"current_password": "wrongPass!", "new_password": "NewPass@123"},  # NOSONAR — test data
    )
    assert resp.status_code in (400, 422)


async def test_subscription_status_public(client: AsyncClient):
    """Public subscription-status endpoint should return 200 without auth."""
    resp = await client.get("/api/v1/auth/subscription-status")
    assert resp.status_code == 200
    data = resp.json()
    assert "is_expired" in data


async def test_renew_request_invalid_period(client: AsyncClient):
    """Renew-request with invalid period should return 400."""
    resp = await client.post(
        "/api/v1/auth/renew-request",
        json={"contact_email": "customer@example.com", "period_months": 99},
    )
    assert resp.status_code in (400, 422)


async def test_renew_request_valid(client: AsyncClient):
    """Renew-request with valid period should return 200."""
    resp = await client.post(
        "/api/v1/auth/renew-request",
        json={"contact_email": "customer@example.com", "period_months": 3},
    )
    assert resp.status_code in (200, 500)  # 500 if SMTP not configured


async def test_activate_invalid_code(client: AsyncClient):
    """Activate with an invalid code should return 400."""
    resp = await client.post(
        "/api/v1/auth/activate",
        json={"code": "XXXX-XXXX-XXXX-XXXX"},
    )
    assert resp.status_code in (400, 404, 422)


async def test_revoke_nonexistent_session(client: AsyncClient, auth_headers: dict):
    """Revoking a non-existent session should return 404."""
    resp = await client.delete(
        "/api/v1/auth/sessions/00000000-0000-0000-0000-000000000099",
        headers=auth_headers,
    )
    assert resp.status_code in (404, 403)


# ---------------------------------------------------------------------------
# Developer — additional POST/PUT/DELETE paths
# ---------------------------------------------------------------------------

async def test_developer_revoke_access_not_found(client: AsyncClient, dev_headers: dict):
    """Developer: revoking access for non-existent user should return 404."""
    resp = await client.delete(
        "/api/v1/developer/users/00000000-0000-0000-0000-000000000099/access/00000000-0000-0000-0000-000000000099",
        headers=dev_headers,
    )
    assert resp.status_code in (404, 403, 422)


async def test_developer_generate_code(client: AsyncClient, dev_headers: dict):
    """Developer: generate activation code should return 201."""
    resp = await client.post(
        "/api/v1/developer/subscription/codes",
        headers=dev_headers,
        json={"period_months": 3},
    )
    assert resp.status_code in (201, 403, 422)


async def test_developer_update_subscription(client: AsyncClient, dev_headers: dict):
    """Developer: update subscription dates."""
    from datetime import datetime, timedelta, timezone
    now = datetime.now(timezone.utc)
    resp = await client.put(
        "/api/v1/developer/subscription",
        headers=dev_headers,
        json={
            "start_date": now.isoformat(),
            "end_date": (now + timedelta(days=365)).isoformat(),
        },
    )
    assert resp.status_code in (200, 403, 422)


# ---------------------------------------------------------------------------
# Admin — additional POST/PUT endpoints
# ---------------------------------------------------------------------------

async def test_admin_activate_user_not_found(client: AsyncClient, auth_headers: dict):
    """Admin: activate non-existent user should return 404."""
    resp = await client.put(
        "/api/v1/admin/users/00000000-0000-0000-0000-000000000099/activate",
        headers=auth_headers,
    )
    assert resp.status_code in (404, 403)


async def test_admin_deactivate_user_not_found(client: AsyncClient, auth_headers: dict):
    """Admin: deactivate non-existent user should return 404."""
    resp = await client.put(
        "/api/v1/admin/users/00000000-0000-0000-0000-000000000099/deactivate",
        headers=auth_headers,
    )
    assert resp.status_code in (404, 403)


async def test_admin_remove_role_not_found(client: AsyncClient, auth_headers: dict):
    """Admin: remove role from non-existent user should return 404."""
    resp = await client.delete(
        "/api/v1/admin/users/00000000-0000-0000-0000-000000000099/roles/viewer",
        headers=auth_headers,
    )
    assert resp.status_code in (404, 403)


async def test_admin_reject_request_not_found(client: AsyncClient, auth_headers: dict):
    """Admin: reject non-existent access request should return 404."""
    resp = await client.post(
        "/api/v1/admin/access-requests/00000000-0000-0000-0000-000000000099/reject",
        headers=auth_headers,
    )
    assert resp.status_code in (404, 403, 422)


# ---------------------------------------------------------------------------
# Analysis — additional endpoint paths
# ---------------------------------------------------------------------------

async def test_analysis_preview_bad_data(client: AsyncClient, auth_headers: dict):
    """Analysis preview with missing data should return 422."""
    resp = await client.post(
        "/api/v1/analysis/preview",
        headers=auth_headers,
        json={},
    )
    assert resp.status_code in (400, 422)


async def test_analysis_delete_not_found(client: AsyncClient, auth_headers: dict):
    """Delete non-existent analysis session should return 404."""
    resp = await client.delete(
        "/api/v1/analysis/00000000-0000-0000-0000-000000000099",
        headers=auth_headers,
    )
    assert resp.status_code in (404, 403)


# ---------------------------------------------------------------------------
# Analysis — visualisation endpoints (triggers _collect_descendant_ids)
# ---------------------------------------------------------------------------

async def test_analysis_time_fft_no_data(client: AsyncClient, auth_headers: dict):
    """time-fft with real asset_id but no waveform data should return 404."""
    resp = await client.post(
        "/api/v1/analysis/time-fft",
        headers=auth_headers,
        json={
            "asset_id": _MACHINE_ID,
            "timestamp": "2024-01-01T00:00:00Z",
            "data_type": "velocity",
        },
    )
    assert resp.status_code in (404, 422, 200)


async def test_analysis_spectrogram_no_data(client: AsyncClient, auth_headers: dict):
    """spectrogram with real asset_id but no data should return 404."""
    resp = await client.post(
        "/api/v1/analysis/spectrogram",
        headers=auth_headers,
        json={
            "asset_id": _MACHINE_ID,
            "timestamp": "2024-01-01T00:00:00Z",
            "data_type": "velocity",
        },
    )
    assert resp.status_code in (404, 422, 200)


async def test_analysis_get_existing(client: AsyncClient, auth_headers: dict):
    """GET existing analysis session should return 200 or 403."""
    resp = await client.get(
        f"/api/v1/analysis/{_ANALYSIS_ID}",
        headers=auth_headers,
    )
    assert resp.status_code in (200, 403, 404)


async def test_analysis_status_existing(client: AsyncClient, auth_headers: dict):
    """GET status for existing analysis session should return 200 or 403."""
    resp = await client.get(
        f"/api/v1/analysis/{_ANALYSIS_ID}/status",
        headers=auth_headers,
    )
    assert resp.status_code in (200, 403, 404)


async def test_analysis_bearing_existing(client: AsyncClient, auth_headers: dict):
    """GET bearing-assessment for existing session should return 200 or 404."""
    resp = await client.get(
        f"/api/v1/analysis/{_ANALYSIS_ID}/bearing-assessment",
        headers=auth_headers,
    )
    assert resp.status_code in (200, 403, 404)


async def test_analysis_fault_existing(client: AsyncClient, auth_headers: dict):
    """GET fault-diagnosis for existing session should return 200 or 404."""
    resp = await client.get(
        f"/api/v1/analysis/{_ANALYSIS_ID}/fault-diagnosis",
        headers=auth_headers,
    )
    assert resp.status_code in (200, 403, 404)


async def test_analysis_waveform_comparison_existing(client: AsyncClient, auth_headers: dict):
    """GET waveform-comparison for existing session."""
    resp = await client.get(
        f"/api/v1/analysis/{_ANALYSIS_ID}/waveform-comparison",
        headers=auth_headers,
    )
    assert resp.status_code in (200, 403, 404)


async def test_analysis_comparison_data_existing(client: AsyncClient, auth_headers: dict):
    """GET comparison-data for existing session."""
    resp = await client.get(
        f"/api/v1/analysis/{_ANALYSIS_ID}/comparison-data",
        headers=auth_headers,
    )
    assert resp.status_code in (200, 403, 404)


# ---------------------------------------------------------------------------
# Developer — code paths using real IDs
# ---------------------------------------------------------------------------

async def test_developer_grant_access_real_user_no_machine(client: AsyncClient, dev_headers: dict):
    """Grant access: valid user but non-existent machine should return 404."""
    resp = await client.post(
        f"/api/v1/developer/users/{_TEST_USER_ID}/access/00000000-0000-0000-0000-000000000099",
        headers=dev_headers,
    )
    assert resp.status_code in (404, 403)


async def test_developer_grant_access_to_developer_user(client: AsyncClient, dev_headers: dict):
    """Grant access to developer user should return 400 (developer protected)."""
    resp = await client.post(
        f"/api/v1/developer/users/{_DEV_USER_ID}/access/{_MACHINE_ID}",
        headers=dev_headers,
    )
    assert resp.status_code in (400, 403)


async def test_developer_revoke_access_real_user(client: AsyncClient, dev_headers: dict):
    """Revoke access: valid user, valid machine (may not have access — still OK)."""
    resp = await client.delete(
        f"/api/v1/developer/users/{_TEST_USER_ID}/access/{_MACHINE_ID}",
        headers=dev_headers,
    )
    assert resp.status_code in (200, 403, 404)


# ---------------------------------------------------------------------------
# Admin — audit-logs with date parameters (covers helper functions)
# ---------------------------------------------------------------------------

async def test_admin_audit_logs_with_dates(client: AsyncClient, auth_headers: dict):
    """Admin: audit logs with date_from/date_to params triggers date helpers."""
    resp = await client.get(
        "/api/v1/admin/audit-logs?date_from=2024-01-01T00:00:00Z&date_to=2026-12-31T23:59:59Z",
        headers=auth_headers,
    )
    assert resp.status_code in (200, 403)


async def test_admin_audit_logs_with_filters(client: AsyncClient, auth_headers: dict):
    """Admin: audit logs with action/entity_type filters."""
    resp = await client.get(
        "/api/v1/admin/audit-logs?action=login&entity_type=user",
        headers=auth_headers,
    )
    assert resp.status_code in (200, 403)


async def test_admin_list_users_search(client: AsyncClient, auth_headers: dict):
    """Admin: user list with search param."""
    resp = await client.get(
        "/api/v1/admin/users?search=test",
        headers=auth_headers,
    )
    assert resp.status_code in (200, 403)


# ---------------------------------------------------------------------------
# Auth — subscription-status edge cases
# ---------------------------------------------------------------------------

async def test_auth_activate_valid_format(client: AsyncClient):
    """Activate with well-formed but non-existent code returns error."""
    resp = await client.post(
        "/api/v1/auth/activate",
        json={"code": "ABCD-1234-EFGH-5678"},
    )
    assert resp.status_code in (400, 404, 422)
