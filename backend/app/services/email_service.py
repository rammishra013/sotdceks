"""
Email service — sends OTPs and notifications.
Falls back to console logging when SMTP is not configured (dev mode).
"""

import logging

import aiosmtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from app.config import settings

logger = logging.getLogger(__name__)


def _is_smtp_configured() -> bool:
    return bool(settings.SMTP_USER and settings.SMTP_PASSWORD)


async def send_email(to: str, subject: str, html_body: str) -> bool:
    """Send an email. Returns True on success."""
    if not _is_smtp_configured():
        logger.warning("=" * 60)
        logger.warning("SMTP not configured — printing email to console")
        logger.warning(f"  TO: {to}")
        logger.warning(f"  SUBJECT: {subject}")
        logger.warning(f"  BODY: {html_body}")
        logger.warning("=" * 60)
        return True

    msg = MIMEMultipart("alternative")
    msg["From"] = settings.EMAIL_FROM
    msg["To"] = to
    msg["Subject"] = subject
    msg.attach(MIMEText(html_body, "html"))

    try:
        await aiosmtplib.send(
            msg,
            hostname=settings.SMTP_HOST,
            port=settings.SMTP_PORT,
            username=settings.SMTP_USER,
            password=settings.SMTP_PASSWORD,
            start_tls=True,
        )
        logger.info(f"Email sent to {to}: {subject}")
        return True
    except Exception as e:
        logger.error(f"Failed to send email to {to}: {e}")
        return False


async def send_otp_email(to: str, otp: str, purpose: str) -> bool:
    """Send an OTP email for verification, login, or password reset."""
    purpose_labels = {
        "VERIFY_EMAIL": "Email Verification",
        "RESET_PASSWORD": "Password Reset",
        "LOGIN": "Login Verification",
    }
    label = purpose_labels.get(purpose, purpose)

    html = f"""
    <div style="font-family: Arial, sans-serif; max-width: 480px; margin: 0 auto; padding: 20px;">
        <div style="text-align: center; margin-bottom: 24px;">
            <h1 style="color: #54a0ff; font-size: 28px; margin: 0;">NEXORA</h1>
            <p style="color: #666; font-size: 12px; margin-top: 4px;">Vibration Analysis Platform</p>
        </div>
        <div style="background: #f8f9fa; border-radius: 12px; padding: 32px; text-align: center;">
            <h2 style="color: #333; margin-top: 0;">{label}</h2>
            <p style="color: #666;">Your verification code is:</p>
            <div style="background: #fff; border: 2px solid #54a0ff; border-radius: 8px; padding: 16px; margin: 16px 0;">
                <span style="font-size: 36px; font-weight: bold; letter-spacing: 8px; color: #333;">{otp}</span>
            </div>
            <p style="color: #999; font-size: 13px;">This code expires in 10 minutes.</p>
            <p style="color: #999; font-size: 13px;">If you didn't request this, ignore this email.</p>
        </div>
        <div style="text-align: center; margin-top: 32px; padding-top: 20px; border-top: 1px solid #e5e7eb;">
            <p style="color: #9ca3af; font-size: 11px; margin: 0 0 8px 0;">Powered by</p>
            <img src="https://opex360.ai/logo.png" alt="OpEx360 AI" style="height: 28px; margin: 0 auto;" />
            <p style="color: #6b7280; font-size: 12px; font-weight: 600; margin: 6px 0 0 0; letter-spacing: 0.5px;">OpEx360 AI</p>
            <p style="color: #9ca3af; font-size: 10px; margin: 4px 0 0 0;">Operational Excellence &amp; AI Solutions</p>
        </div>
    </div>
    """
    return await send_email(to, f"NEXORA — {label} Code: {otp}", html)


_SUPPORT_EMAIL = "vsupport@opex360.ai"
_PERIOD_NAMES = {3: "3 months", 6: "6 months", 12: "1 year"}


async def send_renewal_request_email(
    request_code: str,
    period_months: int,
    customer_email: str,
) -> bool:
    """Send a renewal request notification to OpEx360 support."""
    period_name = _PERIOD_NAMES.get(period_months, f"{period_months} months")
    html = f"""
    <div style="font-family: Arial, sans-serif; max-width: 480px; margin: 0 auto; padding: 20px;">
        <div style="text-align: center; margin-bottom: 24px;">
            <h1 style="color: #54a0ff; font-size: 28px; margin: 0;">NEXORA</h1>
            <p style="color: #666; font-size: 12px; margin-top: 4px;">Subscription Renewal Request</p>
        </div>
        <div style="background: #f8f9fa; border-radius: 12px; padding: 32px;">
            <h2 style="color: #333; margin-top: 0;">Renewal Request</h2>
            <table style="width: 100%; border-collapse: collapse;">
                <tr>
                    <td style="padding: 8px 0; color: #666; font-weight: 600;">Customer Email:</td>
                    <td style="padding: 8px 0; color: #333;">{customer_email}</td>
                </tr>
                <tr>
                    <td style="padding: 8px 0; color: #666; font-weight: 600;">Requested Period:</td>
                    <td style="padding: 8px 0; color: #333;">{period_name}</td>
                </tr>
                <tr>
                    <td style="padding: 8px 0; color: #666; font-weight: 600;">Request Code:</td>
                    <td style="padding: 8px 0; color: #333; font-family: monospace; font-size: 16px; font-weight: bold;">{request_code}</td>
                </tr>
            </table>
            <p style="color: #999; font-size: 13px; margin-top: 16px;">
                Please generate an activation code in the Developer Console and share it
                with the customer to complete the renewal.
            </p>
        </div>
        <div style="text-align: center; margin-top: 32px; padding-top: 20px; border-top: 1px solid #e5e7eb;">
            <p style="color: #9ca3af; font-size: 11px; margin: 0 0 8px 0;">Powered by</p>
            <p style="color: #6b7280; font-size: 12px; font-weight: 600; margin: 6px 0 0 0; letter-spacing: 0.5px;">OpEx360 AI</p>
        </div>
    </div>
    """
    return await send_email(
        _SUPPORT_EMAIL,
        f"NEXORA — Renewal Request from {customer_email} ({period_name})",
        html,
    )
