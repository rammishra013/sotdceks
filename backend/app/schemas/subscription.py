"""
Pydantic v2 schemas for the subscription / licensing system.
"""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


# ---------------------------------------------------------------------------
# Developer endpoints — subscription management
# ---------------------------------------------------------------------------

class SubscriptionResponse(BaseModel):
    """Current subscription status returned to the developer."""

    id: UUID
    start_date: datetime
    end_date: datetime
    days_remaining: int
    status: str  # "active" | "expiring_soon" | "expired"

    model_config = ConfigDict(from_attributes=True)


class SubscriptionUpdate(BaseModel):
    """Payload for setting subscription dates."""

    start_date: datetime
    end_date: datetime


class GenerateCodeRequest(BaseModel):
    """Payload for generating a new activation code."""

    period_months: int = Field(..., description="3, 6, or 12")


class ActivationCodeResponse(BaseModel):
    """Single activation code returned to the developer."""

    id: UUID
    code: str
    period_months: int
    is_used: bool
    used_at: datetime | None = None
    created_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Public endpoints — login page renewal flow
# ---------------------------------------------------------------------------

class SubscriptionStatusPublic(BaseModel):
    """Minimal subscription info for the login page (no auth needed)."""

    is_expired: bool
    expiry_date: datetime | None = None


class RenewRequest(BaseModel):
    """Customer selects a renewal period."""

    period_months: int = Field(..., description="3, 6, or 12")
    contact_email: str = Field(..., description="Customer contact email for follow-up")


class RenewRequestResponse(BaseModel):
    """Response after submitting a renewal request."""

    request_code: str
    message: str


class ActivateRequest(BaseModel):
    """Customer submits a 16-digit activation code."""

    code: str = Field(..., min_length=19, max_length=19, description="Format: XXXX-XXXX-XXXX-XXXX")
