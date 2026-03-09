"""
OTP service — generate, hash, verify, and rate-limit one-time passwords.
"""

import logging
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_password_hash, verify_password
from app.models.user import EmailOtp

logger = logging.getLogger(__name__)

OTP_LENGTH = 6
OTP_EXPIRY_MINUTES = 10
MAX_ATTEMPTS = 5


def generate_otp() -> str:
    """Generate a random 6-digit OTP string."""
    return "".join([str(secrets.randbelow(10)) for _ in range(OTP_LENGTH)])


async def create_otp(
    db: AsyncSession,
    user_id,
    email: str,
    purpose: str,
) -> str:
    """Create and store a hashed OTP. Returns the plain OTP for sending."""
    plain_otp = generate_otp()
    otp_hash = get_password_hash(plain_otp)

    otp_record = EmailOtp(
        user_id=user_id,
        email=email,
        otp_hash=otp_hash,
        purpose=purpose,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=OTP_EXPIRY_MINUTES),
    )
    db.add(otp_record)
    await db.commit()

    logger.info(f"OTP created for {email} ({purpose}): {plain_otp}")
    return plain_otp


async def verify_otp(
    db: AsyncSession,
    email: str,
    plain_otp: str,
    purpose: str,
) -> bool:
    """Verify an OTP. Returns True if valid, False otherwise.
    Handles expiry and max-attempts lockout.
    """
    result = await db.execute(
        select(EmailOtp)
        .where(
            and_(
                EmailOtp.email == email,
                EmailOtp.purpose == purpose,
                EmailOtp.used == False,  # noqa: E712
            )
        )
        .order_by(EmailOtp.created_at.desc())
        .limit(1)
    )
    otp_record = result.scalar_one_or_none()

    if otp_record is None:
        return False

    # Check if expired
    if datetime.now(timezone.utc) > otp_record.expires_at:
        logger.warning(f"OTP expired for {email} ({purpose})")
        return False

    # Check max attempts
    if otp_record.attempts >= MAX_ATTEMPTS:
        logger.warning(f"OTP max attempts reached for {email} ({purpose})")
        return False

    # Increment attempts
    otp_record.attempts += 1

    # Verify hash
    if not verify_password(plain_otp, otp_record.otp_hash):
        await db.commit()
        return False

    # Mark as used
    otp_record.used = True
    await db.commit()
    return True
