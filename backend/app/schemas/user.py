"""
Pydantic v2 schemas for authentication and user management.
"""

import re
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, field_serializer


_ROLE_PATTERN = "^(admin|engineer|viewer)$"

_PASSWORD_PATTERN = re.compile(
    r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[@$!%*?&#^()_+\-=])[A-Za-z\d@$!%*?&#^()_+\-=]{8,128}$"
)
_PASSWORD_MSG = (
    "Password must contain at least one uppercase letter, one lowercase letter, "
    "one digit, and one special character (@$!%*?&#^()_+-=)"
)


def _validate_password(v: str) -> str:
    if not _PASSWORD_PATTERN.match(v):
        raise ValueError(_PASSWORD_MSG)
    return v


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------

class UserCreate(BaseModel):
    """Payload for user registration."""

    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(..., min_length=1, max_length=255)
    phone: str | None = None
    requested_role: str = Field(..., pattern=_ROLE_PATTERN)  # Must be one of these roles
    justification: str | None = None

    @field_validator("password")
    @classmethod
    def password_complexity(cls, v: str) -> str:
        return _validate_password(v)


class UserLogin(BaseModel):
    """Payload for email/password login."""

    email: EmailStr
    password: str


class OtpVerify(BaseModel):
    """Payload for email OTP verification."""

    email: EmailStr
    otp: str = Field(..., min_length=6, max_length=6)


class PasswordReset(BaseModel):
    """Payload for resetting a password via OTP."""

    email: EmailStr
    otp: str = Field(..., min_length=6, max_length=6)
    new_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def password_complexity(cls, v: str) -> str:
        return _validate_password(v)


class ChangePassword(BaseModel):
    """Payload for an authenticated password change."""

    current_password: str
    new_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def password_complexity(cls, v: str) -> str:
        return _validate_password(v)


class EmailRequest(BaseModel):
    """Payload containing just an email (for resend-otp, forgot-password)."""

    email: EmailStr


class RefreshRequest(BaseModel):
    """Payload for token refresh."""

    refresh_token: str


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------

class TokenResponse(BaseModel):
    """Returned after successful login or token refresh."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RoleResponse(BaseModel):
    """Nested role representation inside UserResponse."""

    id: UUID
    name: str

    model_config = ConfigDict(from_attributes=True)


class UserResponse(BaseModel):
    """Public user representation (no secrets)."""

    id: UUID
    email: str
    full_name: str | None = None
    phone: str | None = None
    is_active: bool
    email_verified: bool
    roles: list[RoleResponse] = []

    model_config = ConfigDict(from_attributes=True)

    @field_serializer('roles')
    def serialize_roles(self, roles: list[RoleResponse]) -> list[str]:
        """Serialize roles as simple string array for frontend."""
        return [role.name for role in roles]


class UserUpdate(BaseModel):
    """Optional fields for updating profile info."""

    full_name: str | None = None
    phone: str | None = None
    profile_image_url: str | None = None


# ---------------------------------------------------------------------------
# Access request schemas (for admin approval workflow)
# ---------------------------------------------------------------------------

class UserAccessRequestResponse(BaseModel):
    """Response schema for access requests."""

    id: UUID
    user: dict  # {id, email, full_name, phone}
    requested_role: str
    justification: str | None
    status: str
    created_at: datetime
    reviewed_by: UUID | None = None
    reviewed_at: datetime | None = None
    rejection_reason: str | None = None

    model_config = ConfigDict(from_attributes=True)


class ApproveUserRequest(BaseModel):
    """Payload for approving a user access request."""

    assign_role: str = Field(..., pattern=_ROLE_PATTERN)


class RejectUserRequest(BaseModel):
    """Payload for rejecting a user access request."""

    reason: str = Field(..., min_length=1, max_length=500)


class AdminCreateUser(BaseModel):
    """Payload for admin to create a new user (pre-approved, no OTP)."""

    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(..., min_length=1, max_length=255)
    phone: str | None = None
    role: str = Field(..., pattern=_ROLE_PATTERN)

    @field_validator("password")
    @classmethod
    def password_complexity(cls, v: str) -> str:
        return _validate_password(v)
