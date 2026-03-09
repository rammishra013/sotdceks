"""
Admin endpoints — user management, audit logs, system overview.
"""

import logging
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import delete as sql_delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db, require_permissions
from app.core.security import get_password_hash
from app.models.ai import AiMessage, AiSession
from app.models.analysis import AnalysisSession
from app.models.audit import AuditLog
from app.models.data import DataBatch, IngestionLog
from app.models.notification import Notification
from app.models.organization import UserOrganization
from app.models.report import Report
from app.models.subscription import ActivationCode, PlatformSubscription
from app.models.user import EmailOtp, PasswordResetToken, Role, User, UserRole, UserSession, UserAccessRequest
from app.models.asset import UserAssetAccess
from app.schemas.user import AdminCreateUser

logger = logging.getLogger(__name__)

router = APIRouter()

_USER_NOT_FOUND = "User not found"
_TIMEZONE_SUFFIX = "+00:00"
_DEV_EMAIL = "developer@vibra360.com"


# ── Audit-log date-range helpers ─────────────────────────────────────────

def _parse_iso_date(value: str) -> datetime | None:
    """Parse an ISO-8601 date string (with optional Z suffix) into a datetime.

    Returns ``None`` if the string cannot be parsed rather than raising.
    """
    try:
        return datetime.fromisoformat(value.replace('Z', _TIMEZONE_SUFFIX))
    except ValueError:
        return None


def _parse_audit_date_range(
    date_from: str | None,
    date_to: str | None,
    *,
    default_from_hours: int | None = None,
) -> tuple[datetime | None, datetime | None]:
    """Return a ``(date_from_dt, date_to_dt)`` pair from optional ISO strings.

    When *date_from* is absent or unparseable and *default_from_hours* is
    given, ``date_from_dt`` defaults to ``now - default_from_hours``.
    """
    if date_from:
        date_from_dt = _parse_iso_date(date_from)
    else:
        date_from_dt = None

    if date_from_dt is None and default_from_hours is not None:
        date_from_dt = datetime.now(timezone.utc) - timedelta(hours=default_from_hours)

    date_to_dt = _parse_iso_date(date_to) if date_to else None

    return date_from_dt, date_to_dt


def _apply_audit_date_filters(q, count_q, date_from_dt, date_to_dt):
    """Apply timestamp range WHERE clauses to both *q* and *count_q*."""
    if date_from_dt is not None:
        q = q.where(AuditLog.timestamp >= date_from_dt)
        count_q = count_q.where(AuditLog.timestamp >= date_from_dt)
    if date_to_dt is not None:
        q = q.where(AuditLog.timestamp <= date_to_dt)
        count_q = count_q.where(AuditLog.timestamp <= date_to_dt)
    return q, count_q


def _apply_ts_upper(q, date_to_dt):
    """Conditionally add an upper-bound timestamp filter to a single query."""
    if date_to_dt is not None:
        q = q.where(AuditLog.timestamp <= date_to_dt)
    return q


def _apply_audit_field_filters(q, count_q, user_id, action, entity_type):
    """Apply optional field-level WHERE clauses to the audit-log query pair."""
    if user_id:
        q = q.where(AuditLog.user_id == user_id)
        count_q = count_q.where(AuditLog.user_id == user_id)
    if action:
        q = q.where(AuditLog.action.ilike(f"%{action}%"))
        count_q = count_q.where(AuditLog.action.ilike(f"%{action}%"))
    if entity_type:
        q = q.where(AuditLog.entity_type == entity_type)
        count_q = count_q.where(AuditLog.entity_type == entity_type)
    return q, count_q


async def _build_users_map(db, logs) -> dict:
    """Batch-load user emails for a list of audit log rows.

    Developer accounts are masked as 'System' so they stay invisible.
    """
    user_ids = {log.user_id for log in logs if log.user_id}
    users_map: dict = {}
    if user_ids:
        u_result = await db.execute(select(User).where(User.id.in_(user_ids)))
        for u in u_result.scalars().all():
            if u.email == _DEV_EMAIL:
                users_map[u.id] = "System"
            else:
                users_map[u.id] = u.email
    return users_map


def _serialize_audit_log(log, users_map: dict) -> dict:
    """Serialize a single AuditLog ORM row to a JSON-safe dict."""
    return {
        "id": str(log.id),
        "user_id": str(log.user_id) if log.user_id else None,
        "user_email": users_map.get(log.user_id, "Unknown") if log.user_id else None,
        "action": log.action,
        "entity_type": log.entity_type,
        "entity_id": str(log.entity_id) if log.entity_id else None,
        "ip_address": log.ip_address,
        "timestamp": log.timestamp.isoformat() if log.timestamp else None,
        "metadata": log.metadata_,
    }


# ── Helper: check admin role ────────────────────────────────────────────

def _is_admin(user: User) -> bool:
    return any(r.name in ("admin", "super_admin") for r in user.roles)


def _require_admin(user: User):
    if not _is_admin(user):
        raise HTTPException(status_code=403, detail="Admin access required")


def _is_developer(user: User) -> bool:
    return any(r.name == "developer" for r in user.roles)


def _guard_developer_target(target: User):
    """Prevent admin from modifying roles of a developer account."""
    if _is_developer(target):
        raise HTTPException(
            status_code=403,
            detail="Developer accounts are protected — admin cannot alter developer roles."
        )


# ── User management ─────────────────────────────────────────────────────

@router.get("/users")
async def list_users(
    limit: int = 50,
    offset: int = 0,
    search: str | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all users (admin only)."""
    _require_admin(user)

    caller_is_developer = _is_developer(user)

    # Developer accounts are completely invisible to non-developer callers
    # Apply the filter at the query level so count and results are consistent
    q = select(User)
    count_q = select(func.count(User.id))

    if not caller_is_developer:
        # Subquery: user IDs that hold the developer role
        dev_ids = (
            select(UserRole.user_id)
            .join(Role, Role.id == UserRole.role_id)
            .where(Role.name == "developer")
        )
        q = q.where(~User.id.in_(dev_ids))
        count_q = count_q.where(~User.id.in_(dev_ids))

    if search:
        search_filter = User.email.ilike(f"%{search}%") | User.full_name.ilike(f"%{search}%")
        q = q.where(search_filter)
        count_q = count_q.where(search_filter)

    total = (await db.execute(count_q)).scalar() or 0
    q = q.order_by(User.created_at.desc()).offset(offset).limit(limit)

    result = await db.execute(q)
    users = result.scalars().all()

    visible_users = [
        {
            "id": str(u.id),
            "email": u.email,
            "full_name": u.full_name,
            "phone": u.phone,
            "is_active": u.is_active,
            "email_verified": u.email_verified,
            "roles": [r.name for r in u.roles],
            "created_at": u.created_at.isoformat() if u.created_at else None,
        }
        for u in users
    ]

    return {
        "users": visible_users,
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.post("/users/create", status_code=201)
async def create_user(
    payload: AdminCreateUser,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a new user account (admin only). Pre-approved, no email verification needed."""
    _require_admin(user)

    # Check if email already exists
    existing = await db.execute(select(User).where(User.email == payload.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email already registered")

    # Find the role
    role_result = await db.execute(select(Role).where(Role.name == payload.role))
    role = role_result.scalar_one_or_none()
    if not role:
        raise HTTPException(status_code=400, detail=f"Role '{payload.role}' not found")

    # Create user — pre-approved, active, verified
    new_user = User(
        email=payload.email,
        password_hash=get_password_hash(payload.password),
        full_name=payload.full_name,
        phone=payload.phone,
        is_active=True,
        email_verified=True,
        approval_status="approved",
        approved_by=user.id,
        approved_at=datetime.now(timezone.utc),
    )
    db.add(new_user)
    await db.flush()

    # Assign role
    db.add(UserRole(user_id=new_user.id, role_id=role.id))
    await db.commit()

    logger.info("Admin %s created user %s with role %s", user.email, payload.email, payload.role)

    return {
        "id": str(new_user.id),
        "email": new_user.email,
        "full_name": new_user.full_name,
        "phone": new_user.phone,
        "role": payload.role,
        "message": f"User {payload.email} created with role '{payload.role}'",
    }


@router.put("/users/{user_id}/activate")
async def activate_user(
    user_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Activate a user account."""
    _require_admin(user)
    result = await db.execute(select(User).where(User.id == user_id))
    target = result.scalar_one_or_none()
    if target is None:
        raise HTTPException(status_code=404, detail=_USER_NOT_FOUND)
    _guard_developer_target(target)
    target.is_active = True
    await db.commit()
    return {"message": f"User {target.email} activated"}


@router.put("/users/{user_id}/deactivate")
async def deactivate_user(
    user_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Deactivate a user account."""
    _require_admin(user)
    if user_id == user.id:
        raise HTTPException(status_code=400, detail="Cannot deactivate yourself")
    result = await db.execute(select(User).where(User.id == user_id))
    target = result.scalar_one_or_none()
    if target is None:
        raise HTTPException(status_code=404, detail=_USER_NOT_FOUND)
    _guard_developer_target(target)
    target.is_active = False
    await db.commit()
    return {"message": f"User {target.email} deactivated"}


@router.delete("/users/{user_id}", status_code=200)
async def delete_user(
    user_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Permanently delete a user and all their associated records (admin only)."""
    _require_admin(user)
    if user_id == user.id:
        raise HTTPException(status_code=400, detail="Cannot delete yourself")

    result = await db.execute(select(User).where(User.id == user_id))
    target = result.scalar_one_or_none()
    if target is None:
        raise HTTPException(status_code=404, detail=_USER_NOT_FOUND)
    _guard_developer_target(target)

    target_email = target.email

    # ── DELETE: user-specific records that must be removed ──────────────────
    await db.execute(sql_delete(UserRole).where(UserRole.user_id == user_id))
    await db.execute(sql_delete(UserSession).where(UserSession.user_id == user_id))
    await db.execute(sql_delete(EmailOtp).where(EmailOtp.user_id == user_id))
    await db.execute(sql_delete(PasswordResetToken).where(PasswordResetToken.user_id == user_id))
    await db.execute(sql_delete(UserAccessRequest).where(UserAccessRequest.user_id == user_id))
    await db.execute(sql_delete(Notification).where(Notification.user_id == user_id))
    await db.execute(sql_delete(UserAssetAccess).where(UserAssetAccess.user_id == user_id))
    await db.execute(sql_delete(AiMessage).where(
        AiMessage.session_id.in_(select(AiSession.id).where(AiSession.user_id == user_id))
    ))
    await db.execute(sql_delete(AiSession).where(AiSession.user_id == user_id))
    await db.execute(sql_delete(UserOrganization).where(UserOrganization.user_id == user_id))

    # ── SET NULL: preserve shared data, just clear user reference ───────────
    await db.execute(update(AuditLog).where(AuditLog.user_id == user_id).values(user_id=None))
    await db.execute(update(AnalysisSession).where(AnalysisSession.started_by_user_id == user_id).values(started_by_user_id=None))
    await db.execute(update(DataBatch).where(DataBatch.created_by_user_id == user_id).values(created_by_user_id=None))
    await db.execute(update(IngestionLog).where(IngestionLog.user_id == user_id).values(user_id=None))
    await db.execute(update(Report).where(Report.generated_by == user_id).values(generated_by=None))
    await db.execute(update(ActivationCode).where(ActivationCode.created_by == user_id).values(created_by=None))
    await db.execute(update(PlatformSubscription).where(PlatformSubscription.updated_by == user_id).values(updated_by=None))
    await db.execute(update(UserAccessRequest).where(UserAccessRequest.reviewed_by == user_id).values(reviewed_by=None))
    await db.execute(update(User).where(User.approved_by == user_id).values(approved_by=None))

    await db.delete(target)
    await db.commit()

    logger.info("Admin %s permanently deleted user %s", user.email, target_email)
    return {"message": f"User {target_email} permanently deleted"}


@router.post("/users/{user_id}/roles/{role_name}")
async def assign_role(
    user_id: UUID,
    role_name: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Assign a role to a user."""
    _require_admin(user)
    # Block assigning the developer role entirely — only developers can manage developers
    if role_name == "developer":
        raise HTTPException(
            status_code=403,
            detail="The 'developer' role cannot be assigned via the admin panel."
        )
    # Find user
    u_result = await db.execute(select(User).where(User.id == user_id))
    target = u_result.scalar_one_or_none()
    if target is None:
        raise HTTPException(status_code=404, detail=_USER_NOT_FOUND)
    _guard_developer_target(target)
    # Find role
    r_result = await db.execute(select(Role).where(Role.name == role_name))
    role = r_result.scalar_one_or_none()
    if role is None:
        raise HTTPException(status_code=404, detail=f"Role '{role_name}' not found")
    # Check if already assigned
    existing = await db.execute(
        select(UserRole).where(UserRole.user_id == user_id, UserRole.role_id == role.id)
    )
    if existing.scalar_one_or_none():
        return {"message": f"User already has role '{role_name}'"}
    db.add(UserRole(user_id=user_id, role_id=role.id))
    await db.commit()
    return {"message": f"Role '{role_name}' assigned to {target.email}"}


@router.delete("/users/{user_id}/roles/{role_name}")
async def remove_role(
    user_id: UUID,
    role_name: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Remove a role from a user."""
    _require_admin(user)
    # Load target user to check if developer-protected
    t_result = await db.execute(select(User).where(User.id == user_id))
    target = t_result.scalar_one_or_none()
    if target is None:
        raise HTTPException(status_code=404, detail=_USER_NOT_FOUND)
    _guard_developer_target(target)
    r_result = await db.execute(select(Role).where(Role.name == role_name))
    role = r_result.scalar_one_or_none()
    if role is None:
        raise HTTPException(status_code=404, detail=f"Role '{role_name}' not found")
    existing = await db.execute(
        select(UserRole).where(UserRole.user_id == user_id, UserRole.role_id == role.id)
    )
    ur = existing.scalar_one_or_none()
    if ur is None:
        raise HTTPException(status_code=404, detail="User does not have this role")
    await db.delete(ur)
    await db.commit()
    return {"message": f"Role '{role_name}' removed"}


@router.get("/roles")
async def list_roles(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all available roles."""
    _require_admin(user)
    result = await db.execute(select(Role))
    roles = result.scalars().all()
    # Developer role is hidden from non-developer callers
    caller_is_developer = _is_developer(user)
    return [
        {
            "id": str(r.id),
            "name": r.name,
            "permissions": [p.code for p in r.permissions],
        }
        for r in roles
        if caller_is_developer or r.name != "developer"
    ]


# ── Audit logs ───────────────────────────────────────────────────────────

@router.get("/audit-logs")
async def list_audit_logs(
    limit: int = 50,
    offset: int = 0,
    user_id: UUID | None = None,
    action: str | None = None,
    entity_type: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List audit logs with filtering (admin only)."""
    _require_admin(user)

    q = select(AuditLog)
    count_q = select(func.count(AuditLog.id))

    q, count_q = _apply_audit_field_filters(q, count_q, user_id, action, entity_type)

    # Date range filtering
    date_from_dt, date_to_dt = _parse_audit_date_range(date_from, date_to)
    q, count_q = _apply_audit_date_filters(q, count_q, date_from_dt, date_to_dt)

    total = (await db.execute(count_q)).scalar() or 0
    q = q.order_by(AuditLog.timestamp.desc()).offset(offset).limit(limit)

    result = await db.execute(q)
    logs = result.scalars().all()

    users_map = await _build_users_map(db, logs)

    return {
        "logs": [_serialize_audit_log(log, users_map) for log in logs],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get("/audit-logs/stats")
async def audit_log_stats(
    date_from: str | None = None,
    date_to: str | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get audit log statistics (admin only)."""
    _require_admin(user)

    # Apply date range if provided (default to last 24 hours)
    date_from_dt, date_to_dt = _parse_audit_date_range(
        date_from, date_to, default_from_hours=24
    )

    # Total events
    q = _apply_ts_upper(
        select(func.count(AuditLog.id)).where(AuditLog.timestamp >= date_from_dt),
        date_to_dt,
    )
    total_events = (await db.execute(q)).scalar() or 0

    # Unique users
    q = _apply_ts_upper(
        select(func.count(func.distinct(AuditLog.user_id))).where(
            AuditLog.timestamp >= date_from_dt
        ),
        date_to_dt,
    )
    unique_users = (await db.execute(q)).scalar() or 0

    # Top action (most frequent)
    q = _apply_ts_upper(
        select(AuditLog.action, func.count(AuditLog.id).label('count'))
        .where(AuditLog.timestamp >= date_from_dt)
        .group_by(AuditLog.action)
        .order_by(func.count(AuditLog.id).desc())
        .limit(1),
        date_to_dt,
    )
    top_action_row = (await db.execute(q)).first()
    top_action = {"action": top_action_row[0], "count": top_action_row[1]} if top_action_row else None

    # Failed actions (actions containing "fail", "error", "reject" in action name)
    q = _apply_ts_upper(
        select(func.count(AuditLog.id))
        .where(AuditLog.timestamp >= date_from_dt)
        .where(
            AuditLog.action.ilike('%fail%') |
            AuditLog.action.ilike('%error%') |
            AuditLog.action.ilike('%reject%')
        ),
        date_to_dt,
    )
    failed_actions = (await db.execute(q)).scalar() or 0

    # Suspicious activity (multiple failed login attempts, unauthorized access)
    q = _apply_ts_upper(
        select(func.count(AuditLog.id))
        .where(AuditLog.timestamp >= date_from_dt)
        .where(
            AuditLog.action.ilike('%login_fail%') |
            AuditLog.action.ilike('%unauthorized%') |
            AuditLog.action.ilike('%forbidden%')
        ),
        date_to_dt,
    )
    suspicious_activity = (await db.execute(q)).scalar() or 0

    return {
        "total_events": total_events,
        "unique_users": unique_users,
        "top_action": top_action,
        "failed_actions": failed_actions,
        "suspicious_activity": suspicious_activity,
    }


# ── System stats ─────────────────────────────────────────────────────────

@router.get("/stats")
async def system_stats(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """System-level stats for admin dashboard."""
    _require_admin(user)

    # Exclude developer accounts from user counts
    dev_ids = (
        select(UserRole.user_id)
        .join(Role, Role.id == UserRole.role_id)
        .where(Role.name == "developer")
    )
    total_users = (
        await db.execute(select(func.count(User.id)).where(~User.id.in_(dev_ids)))
    ).scalar() or 0
    active_users = (
        await db.execute(
            select(func.count(User.id)).where(User.is_active == True, ~User.id.in_(dev_ids))
        )
    ).scalar() or 0

    from app.models.analysis import AnalysisSession
    total_analyses = (await db.execute(select(func.count(AnalysisSession.id)))).scalar() or 0

    from app.models.report import Report
    total_reports = (await db.execute(select(func.count(Report.id)))).scalar() or 0

    return {
        "total_users": total_users,
        "active_users": active_users,
        "total_analyses": total_analyses,
        "total_reports": total_reports,
    }


# ── Access request management ────────────────────────────────────────────

@router.get("/access-requests/pending")
async def list_pending_access_requests(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all pending user access requests (admin only)."""
    _require_admin(user)

    result = await db.execute(
        select(UserAccessRequest)
        .where(UserAccessRequest.status == 'pending')
        .order_by(UserAccessRequest.created_at.desc())
    )
    requests = result.scalars().all()

    return [
        {
            "id": str(req.id),
            "user": {
                "id": str(req.user.id),
                "email": req.user.email,
                "full_name": req.user.full_name,
                "phone": req.user.phone,
            },
            "requested_role": req.requested_role,
            "justification": req.justification,
            "created_at": req.created_at.isoformat() if req.created_at else None,
        }
        for req in requests
    ]


@router.post("/access-requests/{request_id}/approve")
async def approve_access_request(
    request_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Approve a user access request and assign role."""
    _require_admin(user)

    # Get request
    result = await db.execute(
        select(UserAccessRequest).where(UserAccessRequest.id == request_id)
    )
    access_req = result.scalar_one_or_none()
    if not access_req:
        raise HTTPException(status_code=404, detail="Request not found")

    if access_req.status != 'pending':
        raise HTTPException(status_code=400, detail="Request already processed")

    # Get role (use requested_role from the request)
    role_result = await db.execute(
        select(Role).where(Role.name == access_req.requested_role)
    )
    role = role_result.scalar_one_or_none()
    if not role:
        raise HTTPException(status_code=400, detail=f"Role '{access_req.requested_role}' not found")

    # Update user
    target_user = access_req.user
    target_user.is_active = True
    target_user.approval_status = 'approved'
    target_user.approved_by = user.id
    target_user.approved_at = datetime.now(timezone.utc)

    # Assign role (check if already assigned)
    existing_role = await db.execute(
        select(UserRole).where(
            UserRole.user_id == target_user.id,
            UserRole.role_id == role.id
        )
    )
    if not existing_role.scalar_one_or_none():
        db.add(UserRole(user_id=target_user.id, role_id=role.id))

    # Update request
    access_req.status = 'approved'
    access_req.reviewed_by = user.id
    access_req.reviewed_at = datetime.now(timezone.utc)

    await db.commit()

    logger.info(
        "User %s approved by %s with role %s",
        target_user.email,
        user.email,
        access_req.requested_role
    )

    return {"message": f"User {target_user.email} approved with role '{access_req.requested_role}'"}


@router.post("/access-requests/{request_id}/reject")
async def reject_access_request(
    request_id: UUID,
    reason: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Reject a user access request."""
    _require_admin(user)

    result = await db.execute(
        select(UserAccessRequest).where(UserAccessRequest.id == request_id)
    )
    access_req = result.scalar_one_or_none()
    if not access_req:
        raise HTTPException(status_code=404, detail="Request not found")

    if access_req.status != 'pending':
        raise HTTPException(status_code=400, detail="Request already processed")

    # Update user
    target_user = access_req.user
    target_user.approval_status = 'rejected'

    # Update request
    access_req.status = 'rejected'
    access_req.reviewed_by = user.id
    access_req.reviewed_at = datetime.now(timezone.utc)
    access_req.rejection_reason = reason

    await db.commit()

    logger.info(
        "User %s rejected by %s. Reason: %s",
        target_user.email,
        user.email,
        reason
    )

    return {"message": f"User {target_user.email} rejected"}
