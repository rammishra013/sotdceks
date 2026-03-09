"""
Equipment (asset hierarchy & sensor) management endpoints.
"""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db, require_permissions
from app.models.asset import Asset
from app.models.user import User
from app.schemas.equipment import (
    AssetCreate,
    AssetResponse,
    AssetUpdate,
    BearingConfig,
    EquipmentSummaryResponse,
    SensorCreate,
    SensorResponse,
    SensorUpdate,
)
from app.services.equipment_service import (
    create_asset,
    create_sensor,
    delete_asset,
    delete_sensor,
    get_asset,
    get_asset_detail,
    get_bearing_config,
    get_equipment_summary,
    list_assets,
    update_asset,
    update_bearing_config,
)

router = APIRouter()


# ── Assets ─────────────────────────────────────────────────────────────────

@router.post("/", response_model=AssetResponse, status_code=201)
async def create_asset_endpoint(
    payload: AssetCreate,
    user: User = Depends(require_permissions("MANAGE_EQUIPMENT")),
    db: AsyncSession = Depends(get_db),
):
    """Create a new asset (plant, machine, drive-end, etc.) in the hierarchy."""
    try:
        asset = await create_asset(
            db,
            name=payload.name,
            asset_type=payload.asset_type,
            parent_id=payload.parent_id,
            code=payload.code,
            metadata=payload.metadata,
            organization_id=payload.organization_id,
        )
        return {
            "id": asset.id, "name": asset.name, "asset_type": asset.asset_type,
            "parent_id": asset.parent_id, "organization_id": asset.organization_id,
            "code": asset.code, "metadata_": asset.metadata_,
            "created_at": asset.created_at, "children": [], "sensors": [],
        }
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/", response_model=list[AssetResponse])
async def list_assets_endpoint(
    organization_id: UUID | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return the full asset tree visible to the current user."""
    return await list_assets(db, organization_id=organization_id)


@router.get("/search")
async def search_assets(
    q: str = Query(..., min_length=1),
    asset_type: str | None = None,
    limit: int = 20,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Search assets by name, code, or type."""
    query = select(Asset).where(
        Asset.name.ilike(f"%{q}%") | Asset.code.ilike(f"%{q}%")
    )
    if asset_type:
        query = query.where(Asset.asset_type == asset_type)
    query = query.limit(limit)
    result = await db.execute(query)
    assets = result.scalars().all()
    return [
        {
            "id": str(a.id),
            "name": a.name,
            "asset_type": a.asset_type,
            "code": a.code,
            "parent_id": str(a.parent_id) if a.parent_id else None,
        }
        for a in assets
    ]


@router.get("/summary", response_model=EquipmentSummaryResponse)
async def equipment_summary_endpoint(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return a high-level equipment count summary for the dashboard."""
    return await get_equipment_summary(db)


@router.get("/{asset_id}", response_model=AssetResponse)
async def get_asset_endpoint(
    asset_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve a single asset by ID, including its children and sensors."""
    try:
        return await get_asset_detail(db, asset_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.put("/{asset_id}", response_model=AssetResponse)
async def update_asset_endpoint(
    asset_id: UUID,
    payload: AssetUpdate,
    user: User = Depends(require_permissions("MANAGE_EQUIPMENT")),
    db: AsyncSession = Depends(get_db),
):
    """Update an existing asset's properties."""
    try:
        await update_asset(
            db,
            asset_id,
            name=payload.name,
            asset_type=payload.asset_type,
            code=payload.code,
            metadata=payload.metadata,
        )
        return await get_asset_detail(db, asset_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.delete("/{asset_id}", status_code=204)
async def delete_asset_endpoint(
    asset_id: UUID,
    user: User = Depends(require_permissions("MANAGE_EQUIPMENT")),
    db: AsyncSession = Depends(get_db),
):
    """Delete an asset and all its children (cascade)."""
    try:
        await delete_asset(db, asset_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


async def _asset_has_direct_data(db: AsyncSession, asset_id) -> bool:
    """Return True if *this single asset* (ignoring children) has any measurements or waveforms."""
    from app.models.data import OverallMeasurement, SpectraMeasurement, TimeWaveformMetadata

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


async def _has_data_in_tree(db: AsyncSession, asset: Asset) -> bool:
    """
    Check if an asset or any of its descendants have associated data.

    Returns True if the asset or any child/grandchild has:
    - Overall measurements
    - Spectra measurements
    - Waveform data
    """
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


async def _delete_asset_dependencies(db: AsyncSession, asset_id, analysis_session_cls, report_cls, user_asset_access_cls):
    """Delete all FK-dependent rows for a single asset before deleting it."""
    # Delete reports → sessions
    analysis_result = await db.execute(
        select(analysis_session_cls).where(analysis_session_cls.asset_id == asset_id)
    )
    for session in analysis_result.scalars().all():
        reports_result = await db.execute(
            select(report_cls).where(report_cls.analysis_session_id == session.id)
        )
        for report in reports_result.scalars().all():
            await db.delete(report)
        await db.delete(session)

    # Delete user_asset_access rows
    access_result = await db.execute(
        select(user_asset_access_cls).where(user_asset_access_cls.asset_id == asset_id)
    )
    for access in access_result.scalars().all():
        await db.delete(access)


@router.post("/cleanup-orphaned", status_code=200)
async def cleanup_orphaned_equipment(
    user: User = Depends(require_permissions("MANAGE_EQUIPMENT")),
    db: AsyncSession = Depends(get_db),
):
    """Clean up equipment that has no associated data (checking entire subtree)."""
    from app.models.analysis import AnalysisSession
    from app.models.report import Report
    from app.models.asset import UserAssetAccess

    # Get all assets
    result = await db.execute(select(Asset))
    all_assets = result.scalars().all()

    cleaned = 0
    for asset in all_assets:
        # Check if this asset or any descendants have data
        has_data = await _has_data_in_tree(db, asset)

        if not has_data:
            # Delete children first (dependencies then the child row)
            children_result = await db.execute(
                select(Asset).where(Asset.parent_id == asset.id)
            )
            for child in children_result.scalars().all():
                await _delete_asset_dependencies(db, child.id, AnalysisSession, Report, UserAssetAccess)
                await db.delete(child)

            # Delete parent dependencies then the asset
            await _delete_asset_dependencies(db, asset.id, AnalysisSession, Report, UserAssetAccess)
            await db.delete(asset)
            cleaned += 1

    await db.commit()
    return {"message": f"Cleaned up {cleaned} orphaned equipment", "cleaned": cleaned}


# ── Bearing config ─────────────────────────────────────────────────────────

@router.get("/{asset_id}/config")
async def get_asset_config_endpoint(
    asset_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get the bearing-defect-frequency configuration for an asset."""
    try:
        config = await get_bearing_config(db, asset_id)
        return config or {}
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.put("/{asset_id}/config")
async def update_asset_config_endpoint(
    asset_id: UUID,
    payload: BearingConfig,
    user: User = Depends(require_permissions("MANAGE_EQUIPMENT")),
    db: AsyncSession = Depends(get_db),
):
    """Update the bearing-defect-frequency configuration for an asset."""
    try:
        asset = await update_bearing_config(
            db,
            asset_id,
            config=payload.model_dump(),
        )
        return asset.metadata_ or {}
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


# ── Sensors ────────────────────────────────────────────────────────────────

@router.post("/{asset_id}/sensors", response_model=SensorResponse, status_code=201)
async def create_sensor_endpoint(
    asset_id: UUID,
    payload: SensorCreate,
    user: User = Depends(require_permissions("MANAGE_EQUIPMENT")),
    db: AsyncSession = Depends(get_db),
):
    """Add a sensor to an asset."""
    try:
        return await create_sensor(
            db,
            asset_id=asset_id,
            sensor_type=payload.sensor_type,
            axis=payload.axis,
            unit=payload.unit,
            metadata=payload.metadata,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.put("/{asset_id}/sensors/{sensor_id}", response_model=SensorResponse)
async def update_sensor_endpoint(
    asset_id: UUID,
    sensor_id: UUID,
    payload: SensorUpdate,
    user: User = Depends(require_permissions("MANAGE_EQUIPMENT")),
    db: AsyncSession = Depends(get_db),
):
    """Update a sensor's properties."""
    from app.models.asset import Sensor
    result = await db.execute(
        select(Sensor).where(Sensor.id == sensor_id, Sensor.asset_id == asset_id)
    )
    sensor = result.scalar_one_or_none()
    if sensor is None:
        raise HTTPException(status_code=404, detail="Sensor not found")

    update_data = payload.model_dump(exclude_unset=True)
    if "metadata" in update_data:
        update_data["metadata_"] = update_data.pop("metadata")
    for field, value in update_data.items():
        setattr(sensor, field, value)
    await db.commit()
    await db.refresh(sensor)
    return sensor


@router.delete("/{asset_id}/sensors/{sensor_id}", status_code=204)
async def delete_sensor_endpoint(
    asset_id: UUID,
    sensor_id: UUID,
    user: User = Depends(require_permissions("MANAGE_EQUIPMENT")),
    db: AsyncSession = Depends(get_db),
):
    """Remove a sensor from an asset."""
    try:
        await delete_sensor(db, sensor_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
