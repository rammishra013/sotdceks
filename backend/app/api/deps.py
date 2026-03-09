"""
Shared FastAPI dependencies: database session, current user, permission checks.
"""

from datetime import datetime, timezone
from typing import Any, Callable
from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import decode_token
from app.core.permissions import is_developer
from app.models.user import User
from app.models.asset import UserAssetAccess
from app.models.audit import AuditLog
from app.models.subscription import PlatformSubscription

# ---------------------------------------------------------------------------
# Auth bearer scheme
# ---------------------------------------------------------------------------
bearer_scheme = HTTPBearer(auto_error=False)


# ---------------------------------------------------------------------------
# Current-user dependency
# ---------------------------------------------------------------------------
async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Extract & validate the JWT from the Authorization header, then
    load the corresponding ``User`` row (with roles eagerly loaded).
    """
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication credentials",
        )

    try:
        payload = decode_token(credentials.credentials)
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )

    user_id: str | None = payload.get("sub")
    token_type: str | None = payload.get("type")

    if user_id is None or token_type != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload",
        )

    result = await db.execute(select(User).where(User.id == UUID(user_id)))
    user = result.scalar_one_or_none()

    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
        )

    return user


# ---------------------------------------------------------------------------
# Permission-checking dependency factory
# ---------------------------------------------------------------------------
def require_permissions(*required_perms: str) -> Callable:
    """Return a FastAPI dependency that ensures the current user has **all**
    of the listed permission codes (e.g. ``"UPLOAD_DATA"``, ``"RUN_ANALYSIS"``).
    """

    async def _check(user: User = Depends(get_current_user)) -> User:
        user_perms: set[str] = set()
        for role in user.roles:
            for perm in role.permissions:
                user_perms.add(perm.code)

        missing = set(required_perms) - user_perms
        if missing:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing permissions: {', '.join(sorted(missing))}",
            )
        return user

    return _check


# ---------------------------------------------------------------------------
# Developer-only dependency
# ---------------------------------------------------------------------------
async def require_developer(user: User = Depends(get_current_user)) -> User:
    """Require the current user to hold the 'developer' role.

    Admins and engineers are explicitly excluded — only the developer account
    can access platform-level configuration endpoints.
    """
    if not is_developer(user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Developer access required",
        )
    return user


# ---------------------------------------------------------------------------
# Area (asset) access check
# ---------------------------------------------------------------------------
async def _resolve_root_machine(db: AsyncSession, asset_id: UUID) -> UUID:
    """Walk up the asset tree to find the machine-level ancestor."""
    from app.models.asset import Asset

    visited: set[UUID] = set()
    current_id = asset_id

    while current_id and current_id not in visited:
        visited.add(current_id)
        result = await db.execute(select(Asset).where(Asset.id == current_id))
        asset = result.scalar_one_or_none()
        if asset is None:
            break
        if asset.asset_type == "machine":
            return asset.id
        if asset.parent_id is None:
            return asset.id  # return root even if not "machine"
        current_id = asset.parent_id

    return asset_id


async def verify_asset_access(db: AsyncSession, user: User, asset_id: UUID) -> None:
    """Raise 403 if the user does not have access to the asset's machine.

    Developer role bypasses all area checks.
    """
    if is_developer(user):
        return  # developers have unrestricted access

    machine_id = await _resolve_root_machine(db, asset_id)

    result = await db.execute(
        select(UserAssetAccess).where(
            UserAssetAccess.user_id == user.id,
            UserAssetAccess.asset_id == machine_id,
        )
    )
    if result.scalar_one_or_none() is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this equipment area. "
                   "Contact your developer to request access.",
        )


# ---------------------------------------------------------------------------
# Audit logging helper
# ---------------------------------------------------------------------------
async def create_audit_log(
    db: AsyncSession,
    user_id: UUID,
    action: str,
    entity_type: str | None = None,
    entity_id: UUID | None = None,
    ip_address: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    """Create an audit log entry for user actions."""
    audit_entry = AuditLog(
        user_id=user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        ip_address=ip_address,
        metadata_=metadata,
    )
    db.add(audit_entry)
    # Note: Caller is responsible for committing the transaction


# ---------------------------------------------------------------------------
# Subscription check dependency
# ---------------------------------------------------------------------------
async def check_subscription(  # NOSONAR — FastAPI dependency always returns user when valid; raises on expired
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Block non-developer users when the platform subscription has expired.

    Developer accounts always bypass this check.  Applied as a router-level
    dependency on every protected router except ``/auth`` and ``/developer``.
    """
    if is_developer(user):
        return user

    result = await db.execute(select(PlatformSubscription).limit(1))
    sub = result.scalar_one_or_none()

    if sub is None or sub.end_date <= datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="subscription_expired",
        )

    return user
