"""
Pydantic v2 schemas for report generation and retrieval.
"""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------

class ReportGenerateRequest(BaseModel):
    """Trigger report generation for a completed analysis session."""

    analysis_session_id: UUID
    format: str = "pdf"  # pdf | xlsx | docx


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------

class ReportResponse(BaseModel):
    """Public report representation with enriched metadata."""

    id: UUID
    analysis_session_id: UUID | None = None
    format: str | None = None
    status: str | None = None
    download_url: str | None = None
    file_size_bytes: int | None = None
    created_at: datetime | None = None

    # Enriched fields (populated from joined BearingAssessment / Asset data)
    equipment_name: str | None = None
    drive_end: str | None = None
    condition_stage: int | None = None
    condition_label: str | None = None
    overall_score: float | None = None
    analysis_date: str | None = None

    model_config = ConfigDict(from_attributes=True)
