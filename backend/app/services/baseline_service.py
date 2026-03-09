"""
Baseline service — auto-select baseline and evaluation points from date range.

The baseline is the date with the LOWEST average RMS (best machine health).
The evaluation is the date with the HIGHEST average RMS (worst / most degraded).
"""

import logging
from datetime import date
from uuid import UUID

from sqlalchemy import select, func, cast, Date
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.data import OverallMeasurement

logger = logging.getLogger(__name__)


async def get_daily_rms(
    db: AsyncSession,
    asset_id: UUID,
    date_from: date,
    date_to: date,
) -> list[dict]:
    """Return daily average RMS values for an asset in a date range.

    Returns list of {date, rms} sorted by date ascending.
    """
    result = await db.execute(
        select(
            cast(OverallMeasurement.time, Date).label("mdate"),
            func.avg(OverallMeasurement.value).label("avg_rms"),
        )
        .where(
            OverallMeasurement.asset_id == asset_id,
            OverallMeasurement.detection == "RMS",
            cast(OverallMeasurement.time, Date) >= date_from,
            cast(OverallMeasurement.time, Date) <= date_to,
        )
        .group_by(cast(OverallMeasurement.time, Date))
        .order_by(cast(OverallMeasurement.time, Date))
    )
    rows = result.all()
    return [{"date": r.mdate, "rms": float(r.avg_rms)} for r in rows]


async def get_daily_rms_with_channel_fallback(
    db: AsyncSession,
    asset_id: UUID,
    date_from: date,
    date_to: date,
) -> list[dict]:
    """Return daily RMS, falling back to child measurement channels if needed.

    Tries in order:
    1. Direct asset_id (works if data stored on this asset)
    2. VEL measurement channel child (RMS data typically on velocity channel)
    3. Any child measurement channel with RMS data
    """
    # Try direct asset_id first
    daily = await get_daily_rms(db, asset_id, date_from, date_to)
    if daily:
        return daily

    # Resolve child measurement channels
    from app.services.equipment_discovery_service import resolve_measurement_channels
    channels = await resolve_measurement_channels(db, asset_id)

    if not channels:
        return []

    # Try VEL channel first (RMS is typically on velocity)
    vel_id = channels.get("VEL")
    if vel_id:
        daily = await get_daily_rms(db, vel_id, date_from, date_to)
        if daily:
            return daily

    # Try any other channel
    for ch_name, ch_id in channels.items():
        if ch_name == "VEL":
            continue
        daily = await get_daily_rms(db, ch_id, date_from, date_to)
        if daily:
            return daily

    return []


async def select_baseline_and_evaluation(
    db: AsyncSession,
    asset_id: UUID,
    date_from: date,
    date_to: date,
) -> dict:
    """Auto-select baseline (min RMS) and evaluation (max RMS) dates.

    Uses channel fallback to find RMS data across child measurement channels.

    Returns:
        {
            baseline_date, baseline_rms,
            eval_date, eval_rms,
            all_dates: [{date, rms}, ...],
            total_measurements: int
        }
    """
    daily = await get_daily_rms_with_channel_fallback(db, asset_id, date_from, date_to)

    if not daily:
        return {
            "baseline_date": None,
            "baseline_rms": None,
            "eval_date": None,
            "eval_rms": None,
            "all_dates": [],
            "total_measurements": 0,
        }

    # Baseline = day with lowest RMS (best performance)
    baseline = min(daily, key=lambda d: d["rms"])
    # Evaluation = day with highest RMS (worst performance)
    evaluation = max(daily, key=lambda d: d["rms"])

    return {
        "baseline_date": baseline["date"],
        "baseline_rms": baseline["rms"],
        "eval_date": evaluation["date"],
        "eval_rms": evaluation["rms"],
        "all_dates": daily,
        "total_measurements": len(daily),
    }
