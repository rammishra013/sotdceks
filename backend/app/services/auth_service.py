"""
Auth service — registration, login, token management, password reset.
"""

import logging
from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import func, select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_password_hash,
    hash_token,
    verify_password,
)
from app.core.redis import get_redis
from app.models.user import EmailOtp, Role, User, UserRole, UserSession, UserAccessRequest
from app.models.notification import Notification
from app.models.subscription import PlatformSubscription
from app.services.email_service import send_otp_email
from app.services.otp_service import create_otp, verify_otp

logger = logging.getLogger(__name__)

_EXPIRING_SOON_DAYS = 20


async def register_user(
    db: AsyncSession,
    email: str,
    password: str,
    full_name: str,
    phone: str | None = None,
    requested_role: str = "viewer",
    justification: str | None = None,
) -> User:
    """Create a new user and send verification OTP. User needs admin approval to login."""
    # Check if email already exists
    result = await db.execute(select(User).where(User.email == email))
    existing = result.scalar_one_or_none()
    if existing:
        raise ValueError("Email already registered")

    # Create user with pending approval status
    user = User(
        email=email,
        password_hash=get_password_hash(password),
        full_name=full_name,
        phone=phone,
        is_active=False,  # Cannot login until approved
        email_verified=False,
        approval_status='pending',  # Needs admin approval
    )
    db.add(user)
    await db.flush()  # Get user.id before commit

    # Create access request for admin review
    access_request = UserAccessRequest(
        user_id=user.id,
        requested_role=requested_role,
        justification=justification,
        status='pending',
    )
    db.add(access_request)

    await db.commit()
    await db.refresh(user)

    # Send verification OTP
    otp = await create_otp(db, user.id, email, "VERIFY_EMAIL")
    await send_otp_email(email, otp, "VERIFY_EMAIL")

    return user


async def verify_email(db: AsyncSession, email: str, otp: str) -> bool:
    """Verify a user's email with OTP."""
    valid = await verify_otp(db, email, otp, "VERIFY_EMAIL")
    if not valid:
        return False

    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()
    if user:
        user.email_verified = True
        await db.commit()
    return True


async def resend_verification_otp(db: AsyncSession, email: str) -> bool:
    """Re-send verification OTP for an unverified user."""
    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()
    if not user:
        raise ValueError("User not found")
    if user.email_verified:
        raise ValueError("Email already verified")

    otp = await create_otp(db, user.id, email, "VERIFY_EMAIL")
    await send_otp_email(email, otp, "VERIFY_EMAIL")
    return True


async def _check_account_lockout(email: str) -> None:
    """Check if the account is locked due to too many failed login attempts."""
    try:
        from app.config import settings
        redis = await get_redis()
        key = f"lockout:{email}"
        locked = await redis.get(key)
        if locked:
            ttl = await redis.ttl(key)
            raise ValueError(
                f"Account temporarily locked due to too many failed attempts. "
                f"Try again in {max(ttl // 60, 1)} minute(s)."
            )
    except ValueError:
        raise
    except Exception:
        pass  # Redis unavailable — skip lockout check


async def _record_failed_login(email: str) -> None:
    """Increment the failed login counter; lock account after threshold."""
    try:
        from app.config import settings
        redis = await get_redis()
        key = f"login_failures:{email}"
        failures = await redis.incr(key)
        await redis.expire(key, settings.ACCOUNT_LOCKOUT_MINUTES * 60)

        if failures >= settings.ACCOUNT_LOCKOUT_ATTEMPTS:
            lockout_key = f"lockout:{email}"
            await redis.setex(lockout_key, settings.ACCOUNT_LOCKOUT_MINUTES * 60, "1")
            await redis.delete(key)
            logger.warning("Account locked: %s after %d failures", email, failures)
    except Exception:
        pass  # Redis unavailable — skip


async def _clear_failed_logins(email: str) -> None:
    """Clear the failed login counter on successful login."""
    try:
        redis = await get_redis()
        await redis.delete(f"login_failures:{email}")
    except Exception:
        pass


async def login_user(
    db: AsyncSession,
    email: str,
    password: str,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> dict:
    """Authenticate and return tokens + user."""
    # Check lockout before attempting auth
    await _check_account_lockout(email)

    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()

    if not user or not verify_password(password, user.password_hash):
        await _record_failed_login(email)
        raise ValueError("Invalid email or password")

    if not user.is_active:
        raise ValueError("Account is disabled")

    if not user.email_verified:
        raise ValueError("Email not verified. Please check your inbox.")

    # Check approval status (developer account always bypasses)
    _is_dev = any(r.name == "developer" for r in user.roles)
    if not _is_dev and user.approval_status != 'approved':
        raise ValueError(
            "Your account is pending admin approval. "
            "You will receive an email once approved."
        )

    # Successful login — clear failure counter
    await _clear_failed_logins(email)

    # Create tokens
    token_data = {"sub": str(user.id)}
    access_token = create_access_token(token_data)
    refresh_token = create_refresh_token(token_data)

    # Store session
    session = UserSession(
        user_id=user.id,
        ip_address=ip_address,
        user_agent=user_agent,
        refresh_token_hash=hash_token(refresh_token),
        is_active=True,
    )
    db.add(session)
    await db.commit()

    # Notify admin users when subscription is expiring soon
    _is_admin = any(r.name == "admin" for r in user.roles)
    if _is_admin and not _is_dev:
        await _maybe_notify_expiring_subscription(db, user)

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "user": user,
    }


async def refresh_tokens(db: AsyncSession, refresh_token: str) -> dict:
    """Validate refresh token and issue new token pair."""
    try:
        payload = decode_token(refresh_token)
    except Exception:
        raise ValueError("Invalid refresh token")

    if payload.get("type") != "refresh":
        raise ValueError("Not a refresh token")

    user_id = payload.get("sub")
    if not user_id:
        raise ValueError("Invalid token payload")

    # Verify against stored session
    result = await db.execute(
        select(UserSession).where(
            and_(
                UserSession.user_id == UUID(user_id),
                UserSession.is_active == True,  # noqa: E712
            )
        ).order_by(UserSession.login_time.desc())
    )
    session = result.scalar_one_or_none()

    if not session:
        raise ValueError("No active session found")

    # Load user
    user_result = await db.execute(select(User).where(User.id == UUID(user_id)))
    user = user_result.scalar_one_or_none()
    if not user or not user.is_active:
        raise ValueError("User not found or inactive")

    # Issue new tokens
    token_data = {"sub": str(user.id)}
    new_access = create_access_token(token_data)
    new_refresh = create_refresh_token(token_data)

    # Update session with new refresh token hash
    session.refresh_token_hash = hash_token(new_refresh)
    await db.commit()

    return {
        "access_token": new_access,
        "refresh_token": new_refresh,
        "token_type": "bearer",
    }


async def logout_user(db: AsyncSession, user_id: UUID) -> None:
    """Deactivate all active sessions for the user."""
    result = await db.execute(
        select(UserSession).where(
            and_(
                UserSession.user_id == user_id,
                UserSession.is_active == True,  # noqa: E712
            )
        )
    )
    sessions = result.scalars().all()
    for session in sessions:
        session.is_active = False
        session.logout_time = datetime.now(timezone.utc)
    await db.commit()

    # Also blacklist the access token in Redis (optional, belt-and-suspenders)
    try:
        redis = await get_redis()
        await redis.setex(f"blacklist:{user_id}", 900, "1")  # 15 min = access token TTL
    except Exception:
        pass


async def forgot_password(db: AsyncSession, email: str) -> None:
    """Send password reset OTP. Always returns without error to avoid email enumeration."""
    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()
    if user:  # Don't reveal whether email exists — send only when user found
        otp = await create_otp(db, user.id, email, "RESET_PASSWORD")
        await send_otp_email(email, otp, "RESET_PASSWORD")


async def reset_password(
    db: AsyncSession,
    email: str,
    otp: str,
    new_password: str,
) -> bool:
    """Reset password using OTP."""
    valid = await verify_otp(db, email, otp, "RESET_PASSWORD")
    if not valid:
        raise ValueError("Invalid or expired OTP")

    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()
    if not user:
        raise ValueError("User not found")

    user.password_hash = get_password_hash(new_password)

    # Invalidate all sessions (force re-login)
    sessions_result = await db.execute(
        select(UserSession).where(
            and_(
                UserSession.user_id == user.id,
                UserSession.is_active == True,  # noqa: E712
            )
        )
    )
    for session in sessions_result.scalars().all():
        session.is_active = False
        session.logout_time = datetime.now(timezone.utc)

    await db.commit()
    return True


async def change_password(
    db: AsyncSession,
    user: User,
    current_password: str,
    new_password: str,
) -> bool:
    """Change password for an authenticated user."""
    if not verify_password(current_password, user.password_hash):
        raise ValueError("Current password is incorrect")

    user.password_hash = get_password_hash(new_password)
    await db.commit()
    return True


async def _maybe_notify_expiring_subscription(db: AsyncSession, user: User) -> None:
    """Create a subscription-expiring notification for an admin if not already sent today."""
    try:
        result = await db.execute(select(PlatformSubscription).limit(1))
        sub = result.scalar_one_or_none()
        if sub is None:
            return

        now = datetime.now(timezone.utc)
        days_remaining = (sub.end_date - now).days
        if days_remaining > _EXPIRING_SOON_DAYS:
            return  # not expiring soon

        # Check if we already notified this user in the last 24 hours
        cutoff = now - timedelta(hours=24)
        existing = await db.execute(
            select(func.count(Notification.id)).where(
                Notification.user_id == user.id,
                Notification.type == "system",
                Notification.title == "Subscription Expiring Soon",
                Notification.created_at >= cutoff,
            )
        )
        if (existing.scalar() or 0) > 0:
            return  # already notified recently

        expiry_str = sub.end_date.strftime("%B %d, %Y")
        notif = Notification(
            user_id=user.id,
            type="system",
            severity="warning",
            title="Subscription Expiring Soon",
            message=(
                f"Your NEXORA subscription expires on {expiry_str} "
                f"({max(days_remaining, 0)} days remaining). "
                "Contact OpEx360 AI to extend your usage."
            ),
        )
        db.add(notif)
        await db.commit()
        logger.info("Subscription expiry notification created for admin %s", user.email)
    except Exception:
        logger.exception("Failed to create subscription expiry notification")
