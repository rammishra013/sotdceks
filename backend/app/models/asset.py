"""
Asset & sensor models with self-referencing hierarchy.
"""

import uuid

from sqlalchemy import Column, DateTime, ForeignKey, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship

from app.core.database import Base

_ASSETS_ID = "assets.id"
_USERS_ID = "users.id"


class Asset(Base):
    __tablename__ = "assets"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"))
    parent_id = Column(UUID(as_uuid=True), ForeignKey(_ASSETS_ID), nullable=True, index=True)
    asset_type = Column(Text, nullable=False, index=True)
    name = Column(Text, nullable=False)
    code = Column(Text)
    metadata_ = Column("metadata", JSONB)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    organization = relationship("Organization", back_populates="assets")
    parent = relationship("Asset", remote_side="Asset.id", back_populates="children")
    children = relationship("Asset", back_populates="parent", lazy="selectin")
    sensors = relationship("Sensor", back_populates="asset", lazy="selectin")


class Sensor(Base):
    __tablename__ = "sensors"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    asset_id = Column(UUID(as_uuid=True), ForeignKey(_ASSETS_ID))
    sensor_type = Column(Text)
    axis = Column(Text)
    unit = Column(Text)
    metadata_ = Column("metadata", JSONB)

    # Relationships
    asset = relationship("Asset", back_populates="sensors")


class UserAssetAccess(Base):
    __tablename__ = "user_asset_access"

    user_id = Column(UUID(as_uuid=True), ForeignKey(_USERS_ID), primary_key=True)
    asset_id = Column(UUID(as_uuid=True), ForeignKey(_ASSETS_ID), primary_key=True)
