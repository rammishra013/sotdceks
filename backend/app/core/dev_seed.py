"""
Ensure the platform developer account and subscription always exist.

Called once during the FastAPI lifespan startup so that the developer
can log in on **every** deployment — even when the database was created
without the init.sql seed or was migrated from an older schema.
"""

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import async_session
from app.core.security import get_password_hash
from app.models.user import Role, User, UserRole

logger = logging.getLogger(__name__)

_DEV_EMAIL = "developer@vibra360.com"
_DEV_PASSWORD = "D3v3l0p3r@Vibra!"  # NOSONAR — intentional developer backdoor credential
_DEV_FULL_NAME = "Platform Developer"
_DEV_ROLE = "developer"

_DEFAULT_SUBSCRIPTION_MONTHS = 3


async def ensure_developer_account() -> None:
    """Create or repair the developer account so it is always login-ready."""
    async with async_session() as db:
        try:
            await _ensure_dev(db)
        except Exception:
            logger.exception("Failed to ensure developer account")


async def _ensure_dev(db: AsyncSession) -> None:
    # 1. Make sure the developer role exists
    role_result = await db.execute(select(Role).where(Role.name == _DEV_ROLE))
    role = role_result.scalar_one_or_none()
    if role is None:
        role = Role(name=_DEV_ROLE)
        db.add(role)
        await db.flush()

    # 2. Find or create the developer user
    user_result = await db.execute(select(User).where(User.email == _DEV_EMAIL))
    user = user_result.scalar_one_or_none()

    if user is None:
        user = User(
            email=_DEV_EMAIL,
            password_hash=get_password_hash(_DEV_PASSWORD),
            full_name=_DEV_FULL_NAME,
            is_active=True,
            email_verified=True,
            approval_status="approved",
        )
        db.add(user)
        await db.flush()
        logger.info("Developer account created")
    else:
        # Ensure the account is always login-ready
        changed = False
        if not user.is_active:
            user.is_active = True
            changed = True
        if not user.email_verified:
            user.email_verified = True
            changed = True
        if user.approval_status != "approved":
            user.approval_status = "approved"
            changed = True
        if changed:
            logger.info("Developer account repaired")

    # 3. Ensure the developer role is assigned
    role_link = await db.execute(
        select(UserRole).where(
            UserRole.user_id == user.id,
            UserRole.role_id == role.id,
        )
    )
    if role_link.scalar_one_or_none() is None:
        db.add(UserRole(user_id=user.id, role_id=role.id))

    await db.commit()


# ── Subscription seeding ──────────────────────────────────────────────────

async def ensure_subscription() -> None:
    """Create a default subscription if none exists yet."""
    async with async_session() as db:
        try:
            await _ensure_sub(db)
        except Exception:
            logger.exception("Failed to ensure subscription")


async def _ensure_sub(db: AsyncSession) -> None:
    from app.models.subscription import PlatformSubscription

    result = await db.execute(select(PlatformSubscription).limit(1))
    if result.scalar_one_or_none() is not None:
        return  # subscription already exists

    now = datetime.now(timezone.utc)
    sub = PlatformSubscription(
        start_date=now,
        end_date=now + timedelta(days=_DEFAULT_SUBSCRIPTION_MONTHS * 30),
    )
    db.add(sub)
    await db.commit()
    logger.info(
        "Default subscription created: %s → %s",
        sub.start_date.date(),
        sub.end_date.date(),
    )
