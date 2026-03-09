"""
Pydantic v2 schemas for data upload and ingestion.
"""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class UploadResponse(BaseModel):
    """Returned after a successful data upload / ingestion."""

    batch_id: UUID
    file_type: str
    status: str
    rows_inserted: int
    filename: str | None = None

    model_config = ConfigDict(from_attributes=True)


class DateRangeResponse(BaseModel):
    """Date range summary for an asset's data."""

    min_date: date | None = None
    max_date: date | None = None
    total_batches: int = 0

    model_config = ConfigDict(from_attributes=True)


class IngestionLogResponse(BaseModel):
    """Public ingestion log entry."""

    id: UUID
    batch_id: UUID | None = None
    user_id: UUID | None = None
    file_type: str | None = None
    original_filename: str | None = None
    file_size_bytes: int | None = None
    rows_parsed: int | None = None
    rows_inserted: int | None = None
    status: str | None = None
    error_details: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class DataOverviewResponse(BaseModel):
    """High-level data overview for dashboard."""

    total_batches: int = 0
    total_overall_measurements: int = 0
    total_spectra_measurements: int = 0
    total_waveforms: int = 0
    latest_ingestion: datetime | None = None
    batches_by_status: dict[str, int] = {}

    model_config = ConfigDict(from_attributes=True)


class DriveEndResponse(BaseModel):
    """Available drive-ends for an asset."""

    drive_ends: list[str] = []


class TimestampResponse(BaseModel):
    """Available timestamps for an asset."""

    timestamps: list[datetime] = []


class DailyRmsResponse(BaseModel):
    """Daily RMS trend for an asset."""

    dates: list[date] = []
    rms_values: list[float] = []


class BatchResponse(BaseModel):
    """Public data batch representation."""

    id: UUID
    asset_id: UUID | None = None
    measurement_date: date | None = None
    source: str | None = None
    status: str | None = None
    record_count: int | None = None
    error_message: str | None = None
    ingested_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)
