"""
Data upload and ingestion endpoints.
"""

import logging
from uuid import UUID

from fastapi import APIRouter, Body, Depends, HTTPException, UploadFile, File, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db, require_permissions, create_audit_log, verify_asset_access
from app.models.data import (
    DataBatch,
    IngestionLog,
    OverallMeasurement,
    SpectraMeasurement,
    TimeWaveformData,
    TimeWaveformMetadata,
)
from app.models.user import User
from app.schemas.data import (
    DailyRmsResponse,
    DataOverviewResponse,
    DateRangeResponse,
    DriveEndResponse,
    IngestionLogResponse,
    TimestampResponse,
    UploadResponse,
)
from app.services.ingestion_service import (
    get_data_overview,
    get_ingestion_logs,
    ingest_file,
    ingest_multiple_files_with_auto_discovery,
)

router = APIRouter()


@router.post("/upload", response_model=UploadResponse, status_code=201)
async def upload_data(
    asset_id: UUID,
    file: UploadFile = File(...),
    user: User = Depends(require_permissions("UPLOAD_DATA")),
    db: AsyncSession = Depends(get_db),
):
    """Upload a vibration-data file (CSV) for ingestion."""
    await verify_asset_access(db, user, asset_id)

    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only CSV files are supported",
        )

    content = (await file.read()).decode("utf-8")
    try:
        result = await ingest_file(
            db,
            file_content=content,
            filename=file.filename,
            asset_id=asset_id,
            user_id=user.id,
        )

        # Create audit log entry
        await create_audit_log(
            db=db,
            user_id=user.id,
            action="data_upload",
            entity_type="data_batch",
            entity_id=result.get("batch_id") if isinstance(result, dict) else None,
            metadata={
                "asset_id": str(asset_id),
                "filename": file.filename,
                "status": result.get("status") if isinstance(result, dict) else "success",
            },
        )

        return result
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Ingestion failed: {str(e)}",
        )


@router.post("/bulk-import", status_code=202)
async def bulk_import(
    asset_id: UUID,
    files: list[UploadFile] = File(...),
    user: User = Depends(require_permissions("UPLOAD_DATA")),
    db: AsyncSession = Depends(get_db),
):
    """Upload multiple CSV files for bulk ingestion."""
    results = []
    for file in files:
        if not file.filename or not file.filename.lower().endswith(".csv"):
            results.append({"filename": file.filename, "status": "skipped", "error": "Not a CSV file"})
            continue
        content = (await file.read()).decode("utf-8")
        try:
            result = await ingest_file(db, content, file.filename, asset_id, user.id)
            results.append(result)
        except Exception as e:
            results.append({"filename": file.filename, "status": "failed", "error": str(e)})
    return {"results": results, "total": len(files)}


@router.post("/auto-discover", status_code=201)
async def auto_discover_and_ingest(
    overall_file: UploadFile = File(...),
    time_file: UploadFile = File(...),
    spectra_file: UploadFile = File(...),
    user: User = Depends(require_permissions("UPLOAD_DATA")),
    db: AsyncSession = Depends(get_db),
):
    """
    Upload Overall, Time, and Spectra CSV files for auto-discovery and ingestion.

    This endpoint:
    1. Parses all CSVs to extract equipment hierarchy from Point Path
    2. Auto-creates equipment and measurement point records
    3. Ingests all data with proper associations
    """
    # Validate file extensions
    for file in [overall_file, time_file, spectra_file]:
        if not file.filename or not file.filename.lower().endswith(".csv"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"All files must be CSV format. Invalid: {file.filename}",
            )

    try:
        # Read file contents
        overall_content = (await overall_file.read()).decode("utf-8")
        time_content = (await time_file.read()).decode("utf-8")
        spectra_content = (await spectra_file.read()).decode("utf-8")

        files = {
            "overall": overall_content,
            "time": time_content,
            "spectra": spectra_content,
        }

        # Perform auto-discovery and ingestion
        result = await ingest_multiple_files_with_auto_discovery(
            db=db,
            files=files,
            user_id=user.id,
        )

        # Create audit log entry
        await create_audit_log(
            db=db,
            user_id=user.id,
            action="auto_discovery_upload",
            entity_type="data_batch",
            metadata={
                "discovered_equipment_count": len(result["discovered_equipment"]),
                "discovered_points_count": result["discovered_points_count"],
                "ingestion_results_count": len(result["ingestion_results"]),
                "filenames": {
                    "overall": overall_file.filename,
                    "time": time_file.filename,
                    "spectra": spectra_file.filename,
                },
            },
        )

        return result

    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        logger.error(f"Auto-discovery ingestion failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Auto-discovery ingestion failed: {str(e)}",
        )



@router.get("/overview", response_model=DataOverviewResponse)
async def data_overview(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return a high-level summary of all ingested data."""
    return await get_data_overview(db)


@router.get("/logs", response_model=list[IngestionLogResponse])
async def list_ingestion_logs(
    limit: int = 50,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List recent ingestion log entries."""
    return await get_ingestion_logs(db, limit=limit)


@router.get("/{asset_id}/drive-ends", response_model=DriveEndResponse)
async def get_drive_ends(
    asset_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return available drive-end labels for an asset (children of type 'drive_end')."""
    from sqlalchemy import select
    from app.models.asset import Asset

    result = await db.execute(
        select(Asset.name)
        .where(Asset.parent_id == asset_id, Asset.asset_type == "drive_end")
    )
    drive_ends = [row[0] for row in result.all()]
    return {"drive_ends": drive_ends}


@router.get("/{asset_id}/timestamps", response_model=TimestampResponse)
async def get_timestamps(
    asset_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return available measurement timestamps for an asset (including all descendants)."""
    from sqlalchemy import select, distinct
    from app.models.data import OverallMeasurement

    all_ids = await _collect_descendant_ids(db, asset_id)

    result = await db.execute(
        select(distinct(OverallMeasurement.time))
        .where(OverallMeasurement.asset_id.in_(all_ids))
        .order_by(OverallMeasurement.time.desc())
        .limit(100)
    )
    timestamps = [row[0] for row in result.all()]
    return {"timestamps": timestamps}


@router.get("/{asset_id}/date-range", response_model=DateRangeResponse)
async def get_date_range(
    asset_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return the earliest and latest measurement dates for an asset (including all descendants)."""
    from sqlalchemy import select, func, cast, Date
    from app.models.data import DataBatch, OverallMeasurement

    all_ids = await _collect_descendant_ids(db, asset_id)

    # Query date range across all IDs
    meas_result = await db.execute(
        select(
            func.min(cast(OverallMeasurement.time, Date)),
            func.max(cast(OverallMeasurement.time, Date)),
        ).where(OverallMeasurement.asset_id.in_(all_ids))
    )
    meas_row = meas_result.one()

    batch_result = await db.execute(
        select(func.count(DataBatch.id)).where(DataBatch.asset_id.in_(all_ids))
    )
    total_batches = batch_result.scalar() or 0

    return {"min_date": meas_row[0], "max_date": meas_row[1], "total_batches": total_batches}


@router.get("/{asset_id}/waveform-timestamps", response_model=TimestampResponse)
async def get_waveform_timestamps(
    asset_id: UUID,
    data_type: str | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return available waveform timestamps for an asset (including all descendants)."""
    from sqlalchemy import select, distinct

    all_ids = await _collect_descendant_ids(db, asset_id)

    q = (
        select(distinct(TimeWaveformMetadata.timestamp))
        .where(TimeWaveformMetadata.asset_id.in_(all_ids))
        .order_by(TimeWaveformMetadata.timestamp)
    )
    if data_type:
        q = q.where(TimeWaveformMetadata.data_type == data_type)

    result = await db.execute(q)
    timestamps = [row[0].isoformat() for row in result.all()]
    return {"timestamps": timestamps}


@router.get("/{asset_id}/daily-rms", response_model=DailyRmsResponse)
async def get_daily_rms(
    asset_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return daily RMS trend values for an asset (including all descendants)."""
    from sqlalchemy import select, func, cast, Date
    from app.models.data import OverallMeasurement

    all_ids = await _collect_descendant_ids(db, asset_id)

    result = await db.execute(
        select(
            cast(OverallMeasurement.time, Date).label("date"),
            func.avg(OverallMeasurement.value).label("rms"),
        )
        .where(
            OverallMeasurement.asset_id.in_(all_ids),
            OverallMeasurement.detection == "RMS",
        )
        .group_by("date")
        .order_by("date")
    )
    rows = result.all()
    return {
        "dates": [row[0] for row in rows],
        "rms_values": [float(row[1]) for row in rows],
    }


logger = logging.getLogger(__name__)


async def _collect_descendant_ids(db: AsyncSession, asset_id: UUID) -> list[UUID]:
    """Collect asset_id + all descendant IDs (2 levels deep).

    Covers the hierarchy: machine → drive_ends → measurement_channels.
    Data is stored at the measurement_channel level, so we need to traverse
    down from any parent level to find it.
    """
    from app.models.asset import Asset

    children_result = await db.execute(
        select(Asset.id).where(Asset.parent_id == asset_id)
    )
    child_ids = [row[0] for row in children_result.all()]

    grandchild_ids = []
    if child_ids:
        gc_result = await db.execute(
            select(Asset.id).where(Asset.parent_id.in_(child_ids))
        )
        grandchild_ids = [row[0] for row in gc_result.all()]

    return [asset_id] + child_ids + grandchild_ids


async def _asset_has_direct_data(db: AsyncSession, asset_id) -> bool:
    """Return True if this single asset (no children) has any measurements or waveforms."""
    has_overall = await db.execute(
        select(OverallMeasurement).where(OverallMeasurement.asset_id == asset_id).limit(1)
    )
    if has_overall.scalar_one_or_none():
        return True

    has_spectra = await db.execute(
        select(SpectraMeasurement).where(SpectraMeasurement.asset_id == asset_id).limit(1)
    )
    if has_spectra.scalar_one_or_none():
        return True

    has_waveform = await db.execute(
        select(TimeWaveformMetadata).where(TimeWaveformMetadata.asset_id == asset_id).limit(1)
    )
    return has_waveform.scalar_one_or_none() is not None


async def _has_data_in_tree(db: AsyncSession, asset) -> bool:
    """
    Check if an asset or any of its descendants have associated data.

    Returns True if the asset or any child/grandchild has:
    - Overall measurements
    - Spectra measurements
    - Waveform data
    """
    from app.models.asset import Asset

    if await _asset_has_direct_data(db, asset.id):
        return True

    # Recursively check all children
    children_result = await db.execute(
        select(Asset).where(Asset.parent_id == asset.id)
    )
    children = children_result.scalars().all()

    for child in children:
        if await _has_data_in_tree(db, child):
            return True

    return False


async def _delete_batch(db: AsyncSession, batch_id: UUID) -> None:
    """Delete a single data batch and all associated data."""
    # Delete waveform data via metadata join
    wf_ids_q = select(TimeWaveformMetadata.id).where(TimeWaveformMetadata.batch_id == batch_id)
    await db.execute(delete(TimeWaveformData).where(TimeWaveformData.waveform_id.in_(wf_ids_q)))
    await db.execute(delete(TimeWaveformMetadata).where(TimeWaveformMetadata.batch_id == batch_id))
    # Delete measurements
    await db.execute(delete(SpectraMeasurement).where(SpectraMeasurement.batch_id == batch_id))
    await db.execute(delete(OverallMeasurement).where(OverallMeasurement.batch_id == batch_id))
    # Delete logs and batch
    await db.execute(delete(IngestionLog).where(IngestionLog.batch_id == batch_id))
    await db.execute(delete(DataBatch).where(DataBatch.id == batch_id))


@router.delete("/batches/{batch_id}", status_code=204)
async def delete_batch(
    batch_id: UUID,
    user: User = Depends(require_permissions("UPLOAD_DATA")),
    db: AsyncSession = Depends(get_db),
):
    """Delete a data batch and all associated measurements/waveforms."""
    result = await db.execute(select(DataBatch).where(DataBatch.id == batch_id))
    batch = result.scalar_one_or_none()
    if batch is None:
        raise HTTPException(status_code=404, detail="Batch not found")
    await _delete_batch(db, batch_id)
    await db.commit()


async def _delete_asset_sessions_and_reports(db: AsyncSession, asset_id: UUID) -> None:
    """Delete all analysis sessions and their reports for a given asset."""
    from app.models.analysis import AnalysisSession
    from app.models.report import Report

    sessions_result = await db.execute(
        select(AnalysisSession).where(AnalysisSession.asset_id == asset_id)
    )
    for session in sessions_result.scalars().all():
        reports_result = await db.execute(
            select(Report).where(Report.analysis_session_id == session.id)
        )
        for report in reports_result.scalars().all():
            await db.delete(report)
        await db.delete(session)


async def _cleanup_orphaned_asset(db: AsyncSession, asset_id: UUID) -> bool:
    """Delete an asset and its children if no data remains in the tree. Returns True if deleted."""
    from app.models.asset import Asset

    result = await db.execute(select(Asset).where(Asset.id == asset_id))
    asset = result.scalar_one_or_none()
    if not asset or await _has_data_in_tree(db, asset):
        return False

    await _delete_asset_sessions_and_reports(db, asset_id)

    children_result = await db.execute(select(Asset).where(Asset.parent_id == asset_id))
    for child in children_result.scalars().all():
        await _delete_asset_sessions_and_reports(db, child.id)
        await db.delete(child)

    await db.delete(asset)
    logger.info(f"Auto-cleanup: Deleted orphaned equipment {asset.code} (no data remaining)")
    return True


@router.post("/bulk-delete")
async def bulk_delete_batches(
    batch_ids: list[UUID] = Body(..., embed=True),
    user: User = Depends(require_permissions("UPLOAD_DATA")),
    db: AsyncSession = Depends(get_db),
):
    """Delete multiple data batches and all their associated data. Auto-cleanup orphaned equipment."""
    if not batch_ids:
        raise HTTPException(status_code=400, detail="No batch IDs provided")
    if len(batch_ids) > 100:
        raise HTTPException(status_code=400, detail="Maximum 100 batches per request")

    affected_asset_ids: set[UUID] = set()
    deleted = 0

    for bid in batch_ids:
        result = await db.execute(select(DataBatch).where(DataBatch.id == bid))
        batch = result.scalar_one_or_none()
        if batch:
            if batch.asset_id:
                affected_asset_ids.add(batch.asset_id)
            await _delete_batch(db, bid)
            deleted += 1

    await db.commit()

    cleaned_assets = 0
    for asset_id in affected_asset_ids:
        if await _cleanup_orphaned_asset(db, asset_id):
            cleaned_assets += 1

    if cleaned_assets > 0:
        await db.commit()
        logger.info(f"Auto-cleanup: Removed {cleaned_assets} equipment with no data")

    return {"deleted": deleted, "requested": len(batch_ids), "cleaned_equipment": cleaned_assets}
