"""
Developer-only endpoints — area access management, platform configuration,
subscription management.

Only users with the 'developer' role can call these routes.
Admins and engineers are explicitly excluded.
"""

import logging
import secrets
import string
from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import create_audit_log, get_db, require_developer
from app.models.asset import Asset, UserAssetAccess
from app.models.subscription import ActivationCode, PlatformSubscription
from app.models.user import User
from app.schemas.subscription import (
    ActivationCodeResponse,
    GenerateCodeRequest,
    SubscriptionResponse,
    SubscriptionUpdate,
)

router = APIRouter()
logger = logging.getLogger(__name__)


# ── Response schemas ──────────────────────────────────────────────────────

class AreaAccessEntry(BaseModel):
    user_id: UUID
    user_email: str
    user_name: str | None
    machine_id: UUID
    machine_name: str
    machine_code: str | None

    model_config = {"from_attributes": True}


class MachineOut(BaseModel):
    id: UUID
    name: str
    code: str | None
    area_path: str | None  # e.g. "FEED PUMPS > 05G-183A"

    model_config = {"from_attributes": True}


class UserAccessSummary(BaseModel):
    user_id: UUID
    email: str
    full_name: str | None
    roles: list[str]
    accessible_machine_ids: list[UUID]

    model_config = {"from_attributes": True}


# ── List all machines (top-level equipment) ──────────────────────────────

@router.get("/machines", response_model=list[MachineOut])
async def list_machines(
    developer: User = Depends(require_developer),
    db: AsyncSession = Depends(get_db),
):
    """Return all machine-level assets available in the system."""
    result = await db.execute(
        select(Asset).where(Asset.asset_type == "machine").order_by(Asset.name)
    )
    machines = result.scalars().all()

    output = []
    for m in machines:
        area_path: str | None = None
        if m.parent_id:
            parent_result = await db.execute(select(Asset).where(Asset.id == m.parent_id))
            parent = parent_result.scalar_one_or_none()
            if parent:
                area_path = f"{parent.name} > {m.name}"
        output.append(
            MachineOut(id=m.id, name=m.name, code=m.code, area_path=area_path or m.name)
        )
    return output


# ── List all users with their area access ────────────────────────────────

@router.get("/users", response_model=list[UserAccessSummary])
async def list_users_with_access(
    developer: User = Depends(require_developer),
    db: AsyncSession = Depends(get_db),
):
    """Return all non-developer users with their current area (machine) access."""
    result = await db.execute(select(User))
    all_users = result.scalars().unique().all()

    summaries = []
    for u in all_users:
        # Skip the developer account itself
        if any(r.name == "developer" for r in u.roles):
            continue

        access_result = await db.execute(
            select(UserAssetAccess.asset_id).where(UserAssetAccess.user_id == u.id)
        )
        machine_ids = [row[0] for row in access_result.all()]

        summaries.append(
            UserAccessSummary(
                user_id=u.id,
                email=u.email,
                full_name=u.full_name,
                roles=[r.name for r in u.roles],
                accessible_machine_ids=machine_ids,
            )
        )
    return summaries


# ── Grant area access ────────────────────────────────────────────────────

@router.post("/users/{user_id}/access/{machine_id}", status_code=201)
async def grant_access(
    user_id: UUID,
    machine_id: UUID,
    developer: User = Depends(require_developer),
    db: AsyncSession = Depends(get_db),
):
    """Grant a user access to a machine (area)."""
    # Validate user exists and is not a developer
    user_result = await db.execute(select(User).where(User.id == user_id))
    target_user = user_result.scalar_one_or_none()
    if target_user is None:
        raise HTTPException(status_code=404, detail="User not found")
    if any(r.name == "developer" for r in target_user.roles):
        raise HTTPException(status_code=400, detail="Cannot manage access for developer accounts")

    # Validate machine exists
    machine_result = await db.execute(
        select(Asset).where(Asset.id == machine_id, Asset.asset_type == "machine")
    )
    machine = machine_result.scalar_one_or_none()
    if machine is None:
        raise HTTPException(status_code=404, detail="Machine not found")

    # Idempotent insert
    existing = await db.execute(
        select(UserAssetAccess).where(
            UserAssetAccess.user_id == user_id,
            UserAssetAccess.asset_id == machine_id,
        )
    )
    if existing.scalar_one_or_none() is None:
        db.add(UserAssetAccess(user_id=user_id, asset_id=machine_id))

    await create_audit_log(
        db=db,
        user_id=developer.id,
        action="grant_area_access",
        entity_type="user",
        entity_id=user_id,
        metadata={"machine_id": str(machine_id), "machine_name": machine.name},
    )
    await db.commit()
    return {"message": f"Access granted to {machine.name}"}


# ── Revoke area access ───────────────────────────────────────────────────

@router.delete("/users/{user_id}/access/{machine_id}", status_code=200)
async def revoke_access(
    user_id: UUID,
    machine_id: UUID,
    developer: User = Depends(require_developer),
    db: AsyncSession = Depends(get_db),
):
    """Revoke a user's access to a machine (area)."""
    user_result = await db.execute(select(User).where(User.id == user_id))
    target_user = user_result.scalar_one_or_none()
    if target_user is None:
        raise HTTPException(status_code=404, detail="User not found")

    machine_result = await db.execute(select(Asset).where(Asset.id == machine_id))
    machine = machine_result.scalar_one_or_none()

    await db.execute(
        delete(UserAssetAccess).where(
            UserAssetAccess.user_id == user_id,
            UserAssetAccess.asset_id == machine_id,
        )
    )
    await create_audit_log(
        db=db,
        user_id=developer.id,
        action="revoke_area_access",
        entity_type="user",
        entity_id=user_id,
        metadata={"machine_id": str(machine_id), "machine_name": machine.name if machine else "unknown"},
    )
    await db.commit()
    return {"message": "Access revoked"}


# ── Seed all current users with access to all existing machines ──────────

@router.post("/seed-access", status_code=200)
async def seed_all_access(
    developer: User = Depends(require_developer),
    db: AsyncSession = Depends(get_db),
):
    """Grant all non-developer users access to every existing machine.

    Use this once after initial data load so existing users retain access.
    """
    machines_result = await db.execute(
        select(Asset).where(Asset.asset_type == "machine")
    )
    machines = machines_result.scalars().all()

    users_result = await db.execute(select(User).where(User.is_active == True))  # noqa: E712
    all_users = users_result.scalars().unique().all()

    granted = 0
    for u in all_users:
        if any(r.name == "developer" for r in u.roles):
            continue
        for m in machines:
            existing = await db.execute(
                select(UserAssetAccess).where(
                    UserAssetAccess.user_id == u.id,
                    UserAssetAccess.asset_id == m.id,
                )
            )
            if existing.scalar_one_or_none() is None:
                db.add(UserAssetAccess(user_id=u.id, asset_id=m.id))
                granted += 1

    await db.commit()
    return {
        "message": f"Seeded {granted} access entries for {len(all_users)} users across {len(machines)} machines"
    }


# ── Subscription management ──────────────────────────────────────────────

_EXPIRING_SOON_DAYS = 20


def _subscription_status(sub: PlatformSubscription) -> SubscriptionResponse:
    """Build a SubscriptionResponse from the ORM row."""
    now = datetime.now(timezone.utc)
    days_remaining = max((sub.end_date - now).days, 0)
    if sub.end_date <= now:
        status = "expired"
    elif days_remaining <= _EXPIRING_SOON_DAYS:
        status = "expiring_soon"
    else:
        status = "active"
    return SubscriptionResponse(
        id=sub.id,
        start_date=sub.start_date,
        end_date=sub.end_date,
        days_remaining=days_remaining,
        status=status,
    )


@router.get("/subscription", response_model=SubscriptionResponse)
async def get_subscription(
    developer: User = Depends(require_developer),
    db: AsyncSession = Depends(get_db),
):
    """Get the current platform subscription status."""
    result = await db.execute(select(PlatformSubscription).limit(1))
    sub = result.scalar_one_or_none()
    if sub is None:
        raise HTTPException(status_code=404, detail="No subscription found")
    return _subscription_status(sub)


@router.put("/subscription", response_model=SubscriptionResponse)
async def update_subscription(
    payload: SubscriptionUpdate,
    developer: User = Depends(require_developer),
    db: AsyncSession = Depends(get_db),
):
    """Set subscription dates."""
    result = await db.execute(select(PlatformSubscription).limit(1))
    sub = result.scalar_one_or_none()
    if sub is None:
        sub = PlatformSubscription(
            start_date=payload.start_date,
            end_date=payload.end_date,
            updated_by=developer.id,
        )
        db.add(sub)
    else:
        sub.start_date = payload.start_date
        sub.end_date = payload.end_date
        sub.updated_by = developer.id
        sub.updated_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(sub)
    logger.info("Subscription updated by %s: %s → %s", developer.email, sub.start_date.date(), sub.end_date.date())
    return _subscription_status(sub)


def _generate_activation_code() -> str:
    """Generate a 16-char alphanumeric code formatted as XXXX-XXXX-XXXX-XXXX."""
    chars = string.ascii_uppercase + string.digits
    raw = "".join(secrets.choice(chars) for _ in range(16))
    return f"{raw[:4]}-{raw[4:8]}-{raw[8:12]}-{raw[12:16]}"


@router.post("/subscription/codes", response_model=ActivationCodeResponse, status_code=201)
async def generate_activation_code(
    payload: GenerateCodeRequest,
    developer: User = Depends(require_developer),
    db: AsyncSession = Depends(get_db),
):
    """Generate a new activation code for a customer renewal."""
    if payload.period_months not in (3, 6, 12):
        raise HTTPException(status_code=400, detail="period_months must be 3, 6, or 12")

    code_str = _generate_activation_code()
    # Ensure uniqueness (extremely unlikely collision, but be safe)
    existing = await db.execute(select(ActivationCode).where(ActivationCode.code == code_str))
    while existing.scalar_one_or_none() is not None:
        code_str = _generate_activation_code()
        existing = await db.execute(select(ActivationCode).where(ActivationCode.code == code_str))

    code = ActivationCode(
        code=code_str,
        period_months=payload.period_months,
        created_by=developer.id,
    )
    db.add(code)
    await db.commit()
    await db.refresh(code)
    logger.info("Activation code generated by %s: %s (%d months)", developer.email, code_str, payload.period_months)
    return code


@router.get("/subscription/codes", response_model=list[ActivationCodeResponse])
async def list_activation_codes(
    developer: User = Depends(require_developer),
    db: AsyncSession = Depends(get_db),
):
    """List all activation codes (used and unused)."""
    result = await db.execute(
        select(ActivationCode).order_by(ActivationCode.created_at.desc())
    )
    return result.scalars().all()
