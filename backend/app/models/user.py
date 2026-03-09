"""
Identity & security models: User, Role, Permission, OTP, sessions.
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.core.database import Base

_USERS_ID = "users.id"
_ROLES_ID = "roles.id"
_PERMISSIONS_ID = "permissions.id"


class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(Text, unique=True, nullable=False, index=True)
    password_hash = Column(Text, nullable=False)
    full_name = Column(Text)
    is_active = Column(Boolean, default=True)
    email_verified = Column(Boolean, default=False)
    profile_image_url = Column(Text)
    phone = Column(Text)
    approval_status = Column(Text, default='pending')  # 'pending' | 'approved' | 'rejected'
    approved_by = Column(UUID(as_uuid=True), ForeignKey(_USERS_ID))
    approved_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # Relationships
    roles = relationship("Role", secondary="user_roles", back_populates="users", lazy="selectin")
    organizations = relationship(
        "Organization", secondary="user_organizations", back_populates="users", lazy="selectin"
    )
    sessions = relationship("UserSession", back_populates="user", lazy="dynamic")
    approver = relationship("User", foreign_keys=[approved_by], remote_side=[id])


class Role(Base):
    __tablename__ = "roles"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(Text, unique=True, nullable=False)

    # Relationships
    users = relationship("User", secondary="user_roles", back_populates="roles", lazy="selectin")
    permissions = relationship(
        "Permission", secondary="role_permissions", back_populates="roles", lazy="selectin"
    )


class Permission(Base):
    __tablename__ = "permissions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code = Column(Text, unique=True, nullable=False)

    # Relationships
    roles = relationship(
        "Role", secondary="role_permissions", back_populates="permissions", lazy="selectin"
    )


class RolePermission(Base):
    __tablename__ = "role_permissions"

    role_id = Column(UUID(as_uuid=True), ForeignKey(_ROLES_ID), primary_key=True)
    permission_id = Column(UUID(as_uuid=True), ForeignKey(_PERMISSIONS_ID), primary_key=True)


class UserRole(Base):
    __tablename__ = "user_roles"

    user_id = Column(UUID(as_uuid=True), ForeignKey(_USERS_ID), primary_key=True)
    role_id = Column(UUID(as_uuid=True), ForeignKey(_ROLES_ID), primary_key=True)


class EmailOtp(Base):
    __tablename__ = "email_otps"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey(_USERS_ID))
    email = Column(Text, nullable=False)
    otp_hash = Column(Text, nullable=False)
    purpose = Column(Text, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    used = Column(Boolean, default=False)
    attempts = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User")


class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey(_USERS_ID))
    token_hash = Column(Text, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    used = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User")


class UserSession(Base):
    __tablename__ = "user_sessions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey(_USERS_ID))
    login_time = Column(DateTime(timezone=True), server_default=func.now())
    logout_time = Column(DateTime(timezone=True))
    ip_address = Column(Text)
    user_agent = Column(Text)
    refresh_token_hash = Column(Text)
    is_active = Column(Boolean, default=True)

    user = relationship("User", back_populates="sessions")


class UserAccessRequest(Base):
    """User access requests for admin approval."""
    __tablename__ = "user_access_requests"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey(_USERS_ID, ondelete="CASCADE"))
    requested_role = Column(Text, nullable=False)
    justification = Column(Text)
    status = Column(Text, default="pending")  # 'pending' | 'approved' | 'rejected'
    reviewed_by = Column(UUID(as_uuid=True), ForeignKey(_USERS_ID))
    reviewed_at = Column(DateTime(timezone=True))
    rejection_reason = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    user = relationship("User", foreign_keys=[user_id], lazy="selectin")
    reviewer = relationship("User", foreign_keys=[reviewed_by], lazy="selectin")
