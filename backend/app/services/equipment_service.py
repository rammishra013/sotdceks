"""
Equipment service — CRUD for assets (hierarchical) and sensors.
"""

import logging
from typing import Any
from uuid import UUID

from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.asset import Asset, Sensor

logger = logging.getLogger(__name__)

VALID_ASSET_TYPES = {"plant", "area", "machine", "drive_end", "point"}


async def create_asset(
    db: AsyncSession,
    name: str,
    asset_type: str,
    parent_id: UUID | None = None,
    code: str | None = None,
    metadata: dict[str, Any] | None = None,
    organization_id: UUID | None = None,
) -> Asset:
    """Create a new asset in the hierarchy."""
    if asset_type not in VALID_ASSET_TYPES:
        raise ValueError(f"Invalid asset_type '{asset_type}'. Must be one of: {', '.join(sorted(VALID_ASSET_TYPES))}")

    if parent_id:
        parent = await db.execute(select(Asset).where(Asset.id == parent_id))
        if parent.scalar_one_or_none() is None:
            raise ValueError(f"Parent asset {parent_id} not found")

    asset = Asset(
        name=name,
        asset_type=asset_type,
        parent_id=parent_id,
        code=code,
        metadata_=metadata,
        organization_id=organization_id,
    )
    db.add(asset)
    await db.commit()
    await db.refresh(asset)
    logger.info(f"Created asset: {name} ({asset_type}) id={asset.id}")
    return asset


async def list_assets(
    db: AsyncSession,
    organization_id: UUID | None = None,
) -> list[dict]:
    """Return root-level assets with full tree built in Python.

    We load ALL assets + sensors in two flat queries, then assemble the tree
    as plain dicts.  This avoids recursive lazy-load issues in async SQLAlchemy.
    """
    # 1. Load all assets
    asset_q = select(Asset)
    if organization_id:
        asset_q = asset_q.where(Asset.organization_id == organization_id)
    asset_q = asset_q.order_by(Asset.name)
    asset_rows = (await db.execute(asset_q)).scalars().all()

    # 2. Load all sensors in one go
    asset_ids = [a.id for a in asset_rows]
    sensor_rows = []
    if asset_ids:
        sensor_q = select(Sensor).where(Sensor.asset_id.in_(asset_ids))
        sensor_rows = (await db.execute(sensor_q)).scalars().all()

    # 3. Build sensor lookup
    sensors_by_asset: dict[UUID, list[dict]] = {}
    for s in sensor_rows:
        sensors_by_asset.setdefault(s.asset_id, []).append({
            "id": s.id,
            "asset_id": s.asset_id,
            "sensor_type": s.sensor_type,
            "axis": s.axis,
            "unit": s.unit,
        })

    # 4. Convert assets to dicts
    nodes: dict[UUID, dict] = {}
    for a in asset_rows:
        nodes[a.id] = {
            "id": a.id,
            "name": a.name,
            "asset_type": a.asset_type,
            "parent_id": a.parent_id,
            "organization_id": a.organization_id,
            "code": a.code,
            "metadata_": a.metadata_,
            "created_at": a.created_at,
            "children": [],
            "sensors": sensors_by_asset.get(a.id, []),
        }

    # 5. Assemble tree
    roots: list[dict] = []
    for node in nodes.values():
        pid = node["parent_id"]
        if pid and pid in nodes:
            nodes[pid]["children"].append(node)
        else:
            roots.append(node)

    return roots


async def get_asset(db: AsyncSession, asset_id: UUID) -> Asset:
    """Get a single asset by ID (ORM object for internal use)."""
    result = await db.execute(select(Asset).where(Asset.id == asset_id))
    asset = result.scalar_one_or_none()
    if asset is None:
        raise ValueError(f"Asset {asset_id} not found")
    return asset


async def get_asset_detail(db: AsyncSession, asset_id: UUID) -> dict:
    """Get a single asset with children & sensors as a dict (for API response)."""
    asset = await get_asset(db, asset_id)

    # Load direct children
    children_q = select(Asset).where(Asset.parent_id == asset_id).order_by(Asset.name)
    children = (await db.execute(children_q)).scalars().all()

    # Load sensors for this asset and its children
    all_ids = [asset_id] + [c.id for c in children]
    sensor_q = select(Sensor).where(Sensor.asset_id.in_(all_ids))
    sensors = (await db.execute(sensor_q)).scalars().all()

    sensors_by_asset: dict[UUID, list[dict]] = {}
    for s in sensors:
        sensors_by_asset.setdefault(s.asset_id, []).append({
            "id": s.id, "asset_id": s.asset_id,
            "sensor_type": s.sensor_type, "axis": s.axis, "unit": s.unit,
        })

    return {
        "id": asset.id,
        "name": asset.name,
        "asset_type": asset.asset_type,
        "parent_id": asset.parent_id,
        "organization_id": asset.organization_id,
        "code": asset.code,
        "metadata_": asset.metadata_,
        "created_at": asset.created_at,
        "sensors": sensors_by_asset.get(asset.id, []),
        "children": [
            {
                "id": c.id, "name": c.name, "asset_type": c.asset_type,
                "parent_id": c.parent_id, "organization_id": c.organization_id,
                "code": c.code, "metadata_": c.metadata_, "created_at": c.created_at,
                "children": [], "sensors": sensors_by_asset.get(c.id, []),
            }
            for c in children
        ],
    }


async def update_asset(
    db: AsyncSession,
    asset_id: UUID,
    name: str | None = None,
    asset_type: str | None = None,
    code: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> Asset:
    """Update an asset's properties (only non-None fields)."""
    asset = await get_asset(db, asset_id)

    if name is not None:
        asset.name = name
    if asset_type is not None:
        if asset_type not in VALID_ASSET_TYPES:
            raise ValueError(f"Invalid asset_type '{asset_type}'")
        asset.asset_type = asset_type
    if code is not None:
        asset.code = code
    if metadata is not None:
        asset.metadata_ = metadata

    await db.commit()
    await db.refresh(asset)
    logger.info(f"Updated asset: {asset.name} id={asset_id}")
    return asset


async def delete_asset(db: AsyncSession, asset_id: UUID) -> None:
    """Delete an asset. Children will be orphaned (set parent_id = NULL)."""
    asset = await get_asset(db, asset_id)

    # Orphan children first (set their parent to the deleted asset's parent)
    children_result = await db.execute(
        select(Asset).where(Asset.parent_id == asset_id)
    )
    for child in children_result.scalars().all():
        child.parent_id = asset.parent_id

    await db.delete(asset)
    await db.commit()
    logger.info(f"Deleted asset: {asset.name} id={asset_id}")


async def update_bearing_config(
    db: AsyncSession,
    asset_id: UUID,
    config: dict,
) -> Asset:
    """Store bearing frequency configuration in the asset's metadata."""
    asset = await get_asset(db, asset_id)

    current_meta = asset.metadata_ or {}
    current_meta["bearing_config"] = config
    asset.metadata_ = current_meta

    await db.commit()
    await db.refresh(asset)
    logger.info(f"Updated bearing config for asset {asset.name} id={asset_id}")
    return asset


async def get_bearing_config(db: AsyncSession, asset_id: UUID) -> dict | None:
    """Return the bearing config from an asset's metadata."""
    asset = await get_asset(db, asset_id)
    if asset.metadata_:
        return asset.metadata_.get("bearing_config")
    return None


async def create_sensor(
    db: AsyncSession,
    asset_id: UUID,
    sensor_type: str,
    axis: str | None = None,
    unit: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> Sensor:
    """Add a sensor to an asset."""
    # Verify asset exists
    await get_asset(db, asset_id)

    sensor = Sensor(
        asset_id=asset_id,
        sensor_type=sensor_type,
        axis=axis,
        unit=unit,
        metadata_=metadata,
    )
    db.add(sensor)
    await db.commit()
    await db.refresh(sensor)
    logger.info(f"Created sensor: {sensor_type} ({axis}) on asset {asset_id}")
    return sensor


async def delete_sensor(db: AsyncSession, sensor_id: UUID) -> None:
    """Delete a sensor by ID."""
    result = await db.execute(select(Sensor).where(Sensor.id == sensor_id))
    sensor = result.scalar_one_or_none()
    if sensor is None:
        raise ValueError(f"Sensor {sensor_id} not found")
    await db.delete(sensor)
    await db.commit()
    logger.info(f"Deleted sensor id={sensor_id}")


async def get_equipment_summary(db: AsyncSession) -> dict:
    """Return counts of assets by type and total sensors."""
    # Count assets by type
    result = await db.execute(
        select(Asset.asset_type, func.count(Asset.id))
        .group_by(Asset.asset_type)
    )
    type_counts = {row[0]: row[1] for row in result.all()}

    # Count sensors
    sensor_result = await db.execute(select(func.count(Sensor.id)))
    total_sensors = sensor_result.scalar() or 0

    total_assets = sum(type_counts.values())

    return {
        "total_assets": total_assets,
        "total_plants": type_counts.get("plant", 0),
        "total_machines": type_counts.get("machine", 0),
        "total_drive_ends": type_counts.get("drive_end", 0),
        "total_sensors": total_sensors,
    }
