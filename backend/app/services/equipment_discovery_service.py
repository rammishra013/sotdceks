"""
Equipment auto-discovery service.

Parses CSV Point Path hierarchy and auto-creates equipment records.
"""

import logging
import re
from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.asset import Asset

logger = logging.getLogger(__name__)


def parse_point_path(point_path: str) -> dict[str, str | None]:
    """
    Parse hierarchical Point Path into structured classification.

    Example Point Path:
    \\Hierarchy\\VIBRATION ANALYSIS\\AREA 1\\TRAIN 1\\PROCESS PUMPS\\FEED PUMPS\\05G-108A\\05GM-108A\\MND H VEL

    Returns:
        {
            "discipline": "VIBRATION ANALYSIS",
            "area": "AREA 1",
            "train": "TRAIN 1",
            "equipment_class": "PROCESS PUMPS",
            "equipment_subclass": "FEED PUMPS",
            "equipment_tag": "05G-108A",
            "measurement_point": "05GM-108A",
            "parameter": "MND H VEL",
            "drive_end": "MND",
            "axis": "H",
            "measure_type": "VEL"
        }
    """
    # Remove leading/trailing backslashes and split
    parts = [p.strip() for p in point_path.strip("\\").split("\\") if p.strip()]

    result = {
        "discipline": None,
        "area": None,
        "train": None,
        "equipment_class": None,
        "equipment_subclass": None,
        "equipment_tag": None,
        "measurement_point": None,
        "parameter": None,
        "drive_end": None,
        "axis": None,
        "measure_type": None,
    }

    # Skip "Hierarchy" if present
    offset = 0
    if len(parts) > 0 and parts[0].lower() == "hierarchy":
        offset += 1

    # Parse hierarchy: discipline, area, train, equipment_class, equipment_subclass, equipment_tag, measurement_point, parameter
    if len(parts) > offset:
        result["discipline"] = parts[offset]  # VIBRATION ANALYSIS
    if len(parts) > offset + 1:
        result["area"] = parts[offset + 1]  # AREA 1
    if len(parts) > offset + 2:
        result["train"] = parts[offset + 2]  # TRAIN 1
    if len(parts) > offset + 3:
        result["equipment_class"] = parts[offset + 3]  # PROCESS PUMPS
    if len(parts) > offset + 4:
        result["equipment_subclass"] = parts[offset + 4]  # FEED PUMPS
    if len(parts) > offset + 5:
        result["equipment_tag"] = parts[offset + 5]  # 05G-108A
    if len(parts) > offset + 6:
        result["measurement_point"] = parts[offset + 6]  # 05GM-108A
    if len(parts) > offset + 7:
        result["parameter"] = parts[offset + 7]  # MND H VEL

    # Parse parameter (e.g., "MND H VEL" → drive_end=MND, axis=H, measure_type=VEL)
    if result["parameter"]:
        param_parts = result["parameter"].split()
        if len(param_parts) >= 3:
            result["drive_end"] = param_parts[0]  # MND or MDE
            result["axis"] = param_parts[1]       # H, V, A
            result["measure_type"] = param_parts[2]  # VEL, ACC, ENV
        elif len(param_parts) >= 2:
            result["drive_end"] = param_parts[0]
            result["axis"] = param_parts[1]

    return result


async def get_or_create_equipment(
    db: AsyncSession,
    classification: dict[str, str | None],
) -> Asset:
    """
    Get existing equipment or create new one based on classification.

    Args:
        db: Database session
        classification: Parsed Point Path classification

    Returns:
        Asset record for the equipment
    """
    equipment_tag = classification.get("equipment_tag")
    if not equipment_tag:
        raise ValueError("equipment_tag is required in classification")

    # Check if equipment already exists by tag
    result = await db.execute(
        select(Asset).where(Asset.code == equipment_tag)
    )
    existing = result.scalar_one_or_none()

    if existing:
        # Update classification if needed
        existing_meta = existing.metadata_ or {}
        needs_update = False

        # Update classification fields if they're not set or have changed
        for key in ["discipline", "area", "train", "equipment_class", "equipment_subclass"]:
            if classification.get(key) and existing_meta.get(key) != classification.get(key):
                existing_meta[key] = classification[key]
                needs_update = True

        if needs_update:
            existing.metadata_ = existing_meta
            logger.info(f"Updated classification for equipment: {equipment_tag}")

        return existing

    # Create parent location if needed (Area > Train)
    parent_id = None
    area = classification.get("area")
    train = classification.get("train")

    if area and train:
        # Check for existing location
        location_name = f"{area} - {train}"
        result = await db.execute(
            select(Asset).where(Asset.name == location_name, Asset.asset_type == "location")
        )
        location = result.scalar_one_or_none()

        if not location:
            location = Asset(
                name=location_name,
                asset_type="location",
                code=f"{area}_{train}".replace(" ", "_").upper(),
                metadata_={
                    "discipline": classification.get("discipline"),
                    "area": area,
                    "train": train,
                }
            )
            db.add(location)
            await db.flush()

        parent_id = location.id

    # Create equipment with full classification
    equipment_name = equipment_tag

    equipment = Asset(
        name=equipment_name,
        asset_type="machine",
        code=equipment_tag,
        parent_id=parent_id,
        metadata_={
            "discipline": classification.get("discipline"),
            "area": classification.get("area"),
            "train": classification.get("train"),
            "equipment_class": classification.get("equipment_class"),
            "equipment_subclass": classification.get("equipment_subclass"),
            "equipment_tag": equipment_tag,
        }
    )
    db.add(equipment)
    await db.flush()

    logger.info(f"Created equipment: {equipment_name} (ID: {equipment.id})")
    return equipment


async def get_or_create_drive_end(
    db: AsyncSession,
    parent_equipment: Asset,
    classification: dict[str, str | None],
) -> Asset:
    """
    Get existing drive end or create new one.

    Dedup key: code = "{equipment_tag}_{drive_end}" AND parent_id = equipment.id
    """
    equipment_tag = classification.get("equipment_tag")
    drive_end = classification.get("drive_end")

    if not drive_end:
        raise ValueError("drive_end is required in classification")

    drive_end_code = f"{equipment_tag}_{drive_end}"

    # Check if drive end already exists
    result = await db.execute(
        select(Asset).where(
            Asset.code == drive_end_code,
            Asset.parent_id == parent_equipment.id,
        )
    )
    existing = result.scalar_one_or_none()

    if existing:
        return existing

    drive_end_asset = Asset(
        name=drive_end,
        asset_type="drive_end",
        code=drive_end_code,
        parent_id=parent_equipment.id,
        metadata_={
            "equipment_tag": equipment_tag,
            "drive_end": drive_end,
            "measurement_point": classification.get("measurement_point"),
        }
    )
    db.add(drive_end_asset)
    await db.flush()

    logger.info(f"Created drive end: {drive_end} under {equipment_tag} (ID: {drive_end_asset.id})")
    return drive_end_asset


async def get_or_create_measurement_channel(
    db: AsyncSession,
    parent_drive_end: Asset,
    classification: dict[str, str | None],
) -> Asset:
    """
    Get existing measurement channel or create new one.

    Dedup key: code = "{equipment_tag}_{drive_end}_{measure_type}" AND parent_id = drive_end.id
    """
    equipment_tag = classification.get("equipment_tag")
    drive_end = classification.get("drive_end")
    measure_type = classification.get("measure_type")

    if not measure_type:
        raise ValueError("measure_type is required in classification")

    channel_code = f"{equipment_tag}_{drive_end}_{measure_type}"

    # Check if channel already exists
    result = await db.execute(
        select(Asset).where(
            Asset.code == channel_code,
            Asset.parent_id == parent_drive_end.id,
        )
    )
    existing = result.scalar_one_or_none()

    if existing:
        return existing

    channel_asset = Asset(
        name=measure_type,
        asset_type="measurement_channel",
        code=channel_code,
        parent_id=parent_drive_end.id,
        metadata_={
            "equipment_tag": equipment_tag,
            "drive_end": drive_end,
            "measure_type": measure_type,
            "axis": classification.get("axis"),
            "parameter": classification.get("parameter"),
        }
    )
    db.add(channel_asset)
    await db.flush()

    logger.info(f"Created measurement channel: {channel_code} (ID: {channel_asset.id})")
    return channel_asset


async def resolve_measurement_channels(
    db: AsyncSession,
    drive_end_id: UUID,
) -> dict[str, UUID]:
    """
    Look up measurement_channel children of a drive_end asset.

    Returns dict mapping channel names (uppercase) to their Asset IDs.
    Example: {"ACC": uuid1, "VEL": uuid2, "ENV": uuid3}
    Returns empty dict if no children found (backward compat).
    """
    result = await db.execute(
        select(Asset.name, Asset.id).where(
            Asset.parent_id == drive_end_id,
            Asset.asset_type == "measurement_channel",
        )
    )
    return {row[0].upper(): row[1] for row in result.all()}


async def discover_and_create_equipment_from_point_path(
    db: AsyncSession,
    point_path: str,
) -> tuple[Asset, Asset, Asset]:
    """
    Parse Point Path and auto-create 3-level equipment hierarchy.

    Returns:
        Tuple of (equipment, drive_end, measurement_channel) assets
    """
    classification = parse_point_path(point_path)

    if not classification.get("equipment_tag"):
        raise ValueError(f"Could not parse equipment_tag from Point Path: {point_path}")
    if not classification.get("drive_end"):
        raise ValueError(f"Could not parse drive_end from Point Path: {point_path}")
    if not classification.get("measure_type"):
        raise ValueError(f"Could not parse measure_type from Point Path: {point_path}")

    # Level 1: Create or get equipment (machine)
    equipment = await get_or_create_equipment(db, classification)

    # Level 2: Create or get drive end
    drive_end = await get_or_create_drive_end(
        db, parent_equipment=equipment, classification=classification
    )

    # Level 3: Create or get measurement channel
    measurement_channel = await get_or_create_measurement_channel(
        db, parent_drive_end=drive_end, classification=classification
    )

    return equipment, drive_end, measurement_channel
