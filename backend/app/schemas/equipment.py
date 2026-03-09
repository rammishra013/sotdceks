"""
Pydantic v2 schemas for equipment (assets & sensors).
"""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------

class AssetCreate(BaseModel):
    """Payload for creating a new asset in the hierarchy."""

    name: str = Field(..., min_length=1, max_length=255)
    asset_type: str = Field(..., min_length=1, max_length=100)
    parent_id: UUID | None = None
    organization_id: UUID | None = None
    code: str | None = None
    metadata: dict[str, Any] | None = None


class SensorCreate(BaseModel):
    """Payload for adding a sensor to an asset."""

    sensor_type: str = Field(..., min_length=1, max_length=100)
    axis: str | None = None
    unit: str | None = None
    metadata: dict[str, Any] | None = None


class BearingConfig(BaseModel):
    """Bearing defect frequency configuration."""

    bpfo: float = Field(..., description="Ball Pass Frequency Outer")
    bpfi: float = Field(..., description="Ball Pass Frequency Inner")
    bsf: float = Field(..., description="Ball Spin Frequency")
    ftf: float = Field(..., description="Fundamental Train Frequency")
    run_speed: float = Field(..., description="Running speed in RPM")


class SensorUpdate(BaseModel):
    """Optional fields for updating a sensor."""

    sensor_type: str | None = None
    axis: str | None = None
    unit: str | None = None
    metadata: dict[str, Any] | None = None


class AssetUpdate(BaseModel):
    """Optional fields for updating an asset."""

    name: str | None = None
    asset_type: str | None = None
    code: str | None = None
    metadata: dict[str, Any] | None = None


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------

class SensorResponse(BaseModel):
    """Public sensor representation."""

    id: UUID
    asset_id: UUID | None = None
    sensor_type: str | None = None
    axis: str | None = None
    unit: str | None = None

    model_config = ConfigDict(from_attributes=True)


class AssetResponse(BaseModel):
    """Public asset representation with nested children."""

    id: UUID
    name: str
    asset_type: str
    parent_id: UUID | None = None
    organization_id: UUID | None = None
    code: str | None = None
    metadata_: dict[str, Any] | None = Field(None, alias="metadata_")
    created_at: datetime | None = None
    children: list["AssetResponse"] = []
    sensors: list[SensorResponse] = []

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class EquipmentSummaryResponse(BaseModel):
    """High-level equipment overview for dashboard."""

    total_assets: int = 0
    total_plants: int = 0
    total_machines: int = 0
    total_drive_ends: int = 0
    total_sensors: int = 0
