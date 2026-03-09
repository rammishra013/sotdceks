"""
Report generation and retrieval endpoints.
"""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user, get_db, require_permissions, create_audit_log
from app.core.storage import get_presigned_url
from app.models.analysis import AnalysisSession, BearingAssessment
from app.models.asset import Asset
from app.models.report import Report
from app.models.user import User
from app.schemas.report import ReportGenerateRequest, ReportResponse
from app.services import report_service

router = APIRouter()

_REPORT_NOT_FOUND = "Report not found"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _enrich_response(
    report: Report,
    assessment: BearingAssessment | None = None,
    asset: Asset | None = None,
) -> ReportResponse:
    """Build an enriched ReportResponse from a Report + optional assessment + asset."""
    download_url = None
    if report.storage_path and report.status == "complete":
        try:
            download_url = get_presigned_url(report.storage_path)
        except Exception:
            pass

    resp = ReportResponse(
        id=report.id,
        analysis_session_id=report.analysis_session_id,
        format=report.format,
        status=report.status,
        download_url=download_url,
        file_size_bytes=report.file_size_bytes,
        created_at=report.created_at,
    )

    if assessment:
        resp.condition_stage = assessment.condition_stage
        resp.condition_label = assessment.condition_label
        resp.overall_score = assessment.overall_score
        params = assessment.parameters or {}
        resp.analysis_date = params.get("eval_date")

    if asset:
        resp.drive_end = asset.name
        resp.equipment_name = asset.parent.name if asset.parent else asset.name

    return resp


async def _get_session_data(
    db: AsyncSession, analysis_session_id: UUID | None
) -> tuple[BearingAssessment | None, Asset | None]:
    """Fetch BearingAssessment and Asset (with parent) for a session."""
    if not analysis_session_id:
        return None, None

    # Fetch assessment
    result = await db.execute(
        select(BearingAssessment)
        .where(BearingAssessment.analysis_session_id == analysis_session_id)
        .limit(1)
    )
    assessment = result.scalar_one_or_none()

    # Fetch asset with parent eagerly loaded
    result = await db.execute(
        select(AnalysisSession)
        .options(selectinload(AnalysisSession.asset).selectinload(Asset.parent))
        .where(AnalysisSession.id == analysis_session_id)
    )
    session = result.scalar_one_or_none()
    asset = session.asset if session else None

    return assessment, asset


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.post("/generate", response_model=ReportResponse, status_code=201)
async def generate_report(
    payload: ReportGenerateRequest,
    user: User = Depends(require_permissions("VIEW_REPORTS")),
    db: AsyncSession = Depends(get_db),
):
    """Generate a PDF report for a completed analysis session."""
    try:
        report = await report_service.generate_report(
            db=db,
            analysis_session_id=payload.analysis_session_id,
            user_id=user.id,
        )

        # Create audit log entry
        await create_audit_log(
            db=db,
            user_id=user.id,
            action="report_generate",
            entity_type="report",
            entity_id=report.id,
            metadata={
                "analysis_session_id": str(payload.analysis_session_id),
                "format": payload.format,
                "status": report.status,
            },
        )

        await db.commit()

        assessment, asset = await _get_session_data(db, payload.analysis_session_id)
        return _enrich_response(report, assessment, asset)

    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        await db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Report generation failed: {exc}",
        )


@router.get("/")
async def list_reports(
    analysis_session_id: Optional[UUID] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List reports with pagination."""
    reports, total = await report_service.list_reports(
        db,
        analysis_session_id=analysis_session_id,
        limit=limit,
        offset=offset,
    )

    result = []
    for report in reports:
        assessment, asset = await _get_session_data(db, report.analysis_session_id)
        result.append(_enrich_response(report, assessment, asset))
    return {"reports": result, "total": total}


@router.get("/{report_id}", response_model=ReportResponse)
async def get_report(
    report_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve metadata for a single report."""
    report = await report_service.get_report(db, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail=_REPORT_NOT_FOUND)

    assessment, asset = await _get_session_data(db, report.analysis_session_id)
    return _enrich_response(report, assessment, asset)


@router.get("/{report_id}/download/{fmt}")
async def download_report(
    report_id: UUID,
    fmt: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return a pre-signed download URL for the report."""
    url = await report_service.get_report_download_url(db, report_id)
    if url is None:
        raise HTTPException(
            status_code=404, detail="Report not found or file missing"
        )
    return {"download_url": url}


@router.get("/{report_id}/status")
async def report_status(
    report_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Poll the generation status of a report."""
    report = await report_service.get_report(db, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail=_REPORT_NOT_FOUND)
    return {"id": report.id, "status": report.status}


@router.delete("/{report_id}", status_code=204)
async def delete_report(
    report_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete a report and remove it from object storage."""
    report = await report_service.get_report(db, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail=_REPORT_NOT_FOUND)

    # Remove from S3/MinIO if exists
    if report.storage_path:
        try:
            from app.core.storage import get_storage_client
            from app.config import settings
            client = get_storage_client()
            client.delete_object(Bucket=settings.MINIO_BUCKET, Key=report.storage_path)
        except Exception:
            pass  # File may already be gone

    await db.delete(report)
    await db.commit()
