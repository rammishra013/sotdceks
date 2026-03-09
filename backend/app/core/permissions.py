"""
Permission codes and role-level helpers used across the application.
"""

from app.models.user import User


# ── Permission codes ────────────────────────────────────────────────────────
class P:
    UPLOAD_DATA = "UPLOAD_DATA"
    RUN_ANALYSIS = "RUN_ANALYSIS"
    VIEW_REPORTS = "VIEW_REPORTS"
    MANAGE_USERS = "MANAGE_USERS"
    MANAGE_DATA = "MANAGE_DATA"
    MANAGE_EQUIPMENT = "MANAGE_EQUIPMENT"
    VIEW_DASHBOARD = "VIEW_DASHBOARD"
    USE_AI = "USE_AI"
    MANAGE_AREAS = "MANAGE_AREAS"


# ── Role-level helpers ───────────────────────────────────────────────────────

def is_developer(user: User) -> bool:
    """Return True if the user holds the 'developer' role."""
    return any(r.name == "developer" for r in user.roles)


def is_admin(user: User) -> bool:
    """Return True if the user holds 'admin' or 'super_admin' (but NOT developer)."""
    return any(r.name in ("admin", "super_admin") for r in user.roles)


def is_admin_or_developer(user: User) -> bool:
    return is_developer(user) or is_admin(user)


def get_permission_codes(user: User) -> set[str]:
    codes: set[str] = set()
    for role in user.roles:
        for perm in role.permissions:
            codes.add(perm.code)
    return codes
