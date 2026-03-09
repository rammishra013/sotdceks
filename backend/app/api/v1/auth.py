"""
Authentication & user-management endpoints — fully implemented.
"""

import hashlib
import logging
from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.models.user import User, UserSession
from app.models.subscription import ActivationCode, PlatformSubscription
from app.schemas.user import (
    ChangePassword,
    EmailRequest,
    OtpVerify,
    PasswordReset,
    RefreshRequest,
    TokenResponse,
    UserCreate,
    UserLogin,
    UserResponse,
    UserUpdate,
)
from app.schemas.subscription import (
    ActivateRequest,
    RenewRequest,
    RenewRequestResponse,
    SubscriptionStatusPublic,
)
from app.services.auth_service import (
    change_password as svc_change_password,
    forgot_password as svc_forgot_password,
    login_user,
    logout_user,
    refresh_tokens,
    register_user,
    resend_verification_otp,
    reset_password as svc_reset_password,
    verify_email as svc_verify_email,
)

logger = logging.getLogger(__name__)
router = APIRouter()


# ── Registration & verification ───────────────────────────────────────────

@router.post("/register", response_model=UserResponse, status_code=201)
async def register(payload: UserCreate, db: AsyncSession = Depends(get_db)):
    """Register a new user account. Sends a verification OTP to the email."""
    try:
        user = await register_user(
            db,
            payload.email,
            payload.password,
            payload.full_name,
            payload.phone,
            payload.requested_role,
            payload.justification
        )
        return user
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/verify-email")
async def verify_email(payload: OtpVerify, db: AsyncSession = Depends(get_db)):
    """Verify the user's email address using a 6-digit OTP."""
    success = await svc_verify_email(db, payload.email, payload.otp)
    if not success:
        raise HTTPException(status_code=400, detail="Invalid or expired OTP")
    return {"message": "Email verified successfully"}


@router.post("/resend-otp")
async def resend_otp(payload: EmailRequest, db: AsyncSession = Depends(get_db)):
    """Re-send a verification OTP to the given email."""
    try:
        await resend_verification_otp(db, payload.email)
        return {"message": "OTP sent to your email"}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ── Login / logout / refresh ──────────────────────────────────────────────

@router.post("/login", response_model=TokenResponse)
async def login(payload: UserLogin, request: Request, db: AsyncSession = Depends(get_db)):
    """Authenticate with email and password; return JWT tokens."""
    try:
        result = await login_user(
            db,
            payload.email,
            payload.password,
            ip_address=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
        )
        return TokenResponse(
            access_token=result["access_token"],
            refresh_token=result["refresh_token"],
            token_type=result["token_type"],
        )
    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e))


@router.post("/logout")
async def logout(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Invalidate all active sessions for the current user."""
    await logout_user(db, user.id)
    return {"message": "Logged out successfully"}


@router.post("/refresh", response_model=TokenResponse)
async def refresh(payload: RefreshRequest, db: AsyncSession = Depends(get_db)):
    """Exchange a valid refresh token for a new access + refresh pair."""
    try:
        result = await refresh_tokens(db, payload.refresh_token)
        return TokenResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e))


# ── Password management ──────────────────────────────────────────────────

@router.post("/forgot-password")
async def forgot_password(payload: EmailRequest, db: AsyncSession = Depends(get_db)):
    """Initiate a password-reset flow by sending an OTP to the email."""
    await svc_forgot_password(db, payload.email)
    return {"message": "If the email exists, a reset code has been sent"}


@router.post("/reset-password")
async def reset_password(payload: PasswordReset, db: AsyncSession = Depends(get_db)):
    """Reset the user's password using a valid OTP."""
    try:
        await svc_reset_password(db, payload.email, payload.otp, payload.new_password)
        return {"message": "Password reset successfully"}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/change-password")
async def change_password(
    payload: ChangePassword,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Change the authenticated user's password."""
    try:
        await svc_change_password(db, user, payload.current_password, payload.new_password)
        return {"message": "Password changed successfully"}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ── Profile & sessions ───────────────────────────────────────────────────

@router.get("/me", response_model=UserResponse)
async def get_me(user: User = Depends(get_current_user)):
    """Return the profile of the currently authenticated user."""
    return user


@router.put("/me", response_model=UserResponse)
async def update_me(
    payload: UserUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update the authenticated user's profile fields."""
    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(user, field, value)
    await db.commit()
    await db.refresh(user)
    return user


@router.get("/sessions")
async def list_sessions(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all active sessions for the authenticated user."""
    result = await db.execute(
        select(UserSession).where(
            and_(
                UserSession.user_id == user.id,
                UserSession.is_active == True,  # noqa: E712
            )
        ).order_by(UserSession.login_time.desc())
    )
    sessions = result.scalars().all()
    return [
        {
            "id": str(s.id),
            "login_time": s.login_time.isoformat() if s.login_time else None,
            "ip_address": s.ip_address,
            "user_agent": s.user_agent,
            "is_active": s.is_active,
        }
        for s in sessions
    ]


@router.delete("/sessions/{session_id}")
async def revoke_session(
    session_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Revoke (log out) a specific session by ID."""
    result = await db.execute(
        select(UserSession).where(
            and_(
                UserSession.id == session_id,
                UserSession.user_id == user.id,
            )
        )
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    session.is_active = False
    session.logout_time = datetime.now(timezone.utc)
    await db.commit()
    return {"message": "Session revoked"}


# ── Public subscription endpoints (no auth required) ────────────────────

_PERIOD_LABEL = {3: "3M", 6: "6M", 12: "1Y"}
_SUPPORT_EMAIL = "vsupport@opex360.ai"


@router.get("/subscription-status", response_model=SubscriptionStatusPublic)
async def subscription_status(db: AsyncSession = Depends(get_db)):
    """Minimal subscription info for the login page (no auth)."""
    result = await db.execute(select(PlatformSubscription).limit(1))
    sub = result.scalar_one_or_none()

    if sub is None:
        return SubscriptionStatusPublic(is_expired=True, expiry_date=None)

    now = datetime.now(timezone.utc)
    return SubscriptionStatusPublic(
        is_expired=sub.end_date <= now,
        expiry_date=sub.end_date,
    )


@router.post("/renew-request", response_model=RenewRequestResponse)
async def renew_request(payload: RenewRequest, db: AsyncSession = Depends(get_db)):
    """Customer requests a renewal for a given period.

    Generates a request code and sends an email to OpEx360 support.
    """
    if payload.period_months not in (3, 6, 12):
        raise HTTPException(status_code=400, detail="period_months must be 3, 6, or 12")

    label = _PERIOD_LABEL.get(payload.period_months, "??")
    raw = hashlib.sha256(
        f"{payload.contact_email}{datetime.now(timezone.utc).isoformat()}".encode()
    ).hexdigest()[:6].upper()
    request_code = f"VBR-{label}-{raw}"

    # Send email to support
    from app.services.email_service import send_renewal_request_email
    await send_renewal_request_email(
        request_code=request_code,
        period_months=payload.period_months,
        customer_email=payload.contact_email,
    )

    return RenewRequestResponse(
        request_code=request_code,
        message=(
            f"Renewal request submitted. An email has been sent to {_SUPPORT_EMAIL}. "
            "You will receive a 16-digit activation code once processed."
        ),
    )


@router.post("/activate")
async def activate_subscription(payload: ActivateRequest, db: AsyncSession = Depends(get_db)):
    """Customer enters a 16-digit activation code to extend the subscription."""
    result = await db.execute(
        select(ActivationCode).where(
            ActivationCode.code == payload.code.strip().upper(),
            ActivationCode.is_used == False,  # noqa: E712
        )
    )
    code_row = result.scalar_one_or_none()
    if code_row is None:
        raise HTTPException(status_code=400, detail="Invalid or already used activation code")

    # Mark code as used
    now = datetime.now(timezone.utc)
    code_row.is_used = True
    code_row.used_at = now

    # Extend subscription
    sub_result = await db.execute(select(PlatformSubscription).limit(1))
    sub = sub_result.scalar_one_or_none()

    extension = timedelta(days=code_row.period_months * 30)
    if sub is None:
        sub = PlatformSubscription(start_date=now, end_date=now + extension)
        db.add(sub)
    else:
        # If expired, start from now; if still active, extend from current end
        base = max(sub.end_date, now)
        sub.end_date = base + extension
        sub.updated_at = now

    await db.commit()
    await db.refresh(sub)

    logger.info(
        "Subscription activated with code %s (+%d months), new end: %s",
        code_row.code, code_row.period_months, sub.end_date.date(),
    )
    return {
        "message": f"Subscription renewed for {code_row.period_months} months!",
        "new_end_date": sub.end_date.isoformat(),
    }
