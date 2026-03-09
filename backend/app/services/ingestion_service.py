"""
Ingestion service — CSV parsing and data loading for vibration measurements.

Supports 3 CSV types from the reference app:
- Overall (summary measurements: RMS, Peak, etc.)
- Time (waveform signal data)
- Spectra (frequency-domain data)
"""

import csv
import hashlib
import io
import logging
from datetime import datetime, date, timezone
from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.data import (
    DataBatch,
    IngestionLog,
    OverallMeasurement,
    SpectraMeasurement,
    TimeWaveformData,
    TimeWaveformMetadata,
)
from app.services.equipment_discovery_service import discover_and_create_equipment_from_point_path

logger = logging.getLogger(__name__)


# ── CSV type detection ─────────────────────────────────────────────────────

def detect_csv_type(content: str) -> str:
    """Detect whether a CSV is 'overall', 'time', or 'spectra' from headers."""
    first_line = content.split("\n", 1)[0].lower()

    if "lines" in first_line and "end frequency" in first_line:
        return "spectra"
    elif "samples" in first_line and "max time" in first_line:
        return "time"
    elif "detection" in first_line and "value" in first_line:
        return "overall"
    else:
        raise ValueError(
            "Cannot detect CSV type. Expected columns: "
            "'Value'+'Detection' (overall), 'Samples'+'Max Time' (time), "
            "or 'Lines'+'End Frequency' (spectra)"
        )


# ── Timestamp parsing ──────────────────────────────────────────────────────

def _parse_timestamp(dts: str) -> datetime:
    """Parse various timestamp formats from CSV files."""
    dts = dts.strip()
    formats = [
        "%d/%m/%Y %H:%M",
        "%d/%m/%Y %H:%M:%S",
        "%d/%m/%Y %I:%M:%S %p",
        "%d/%m/%Y %I:%M %p",
        "%d-%m-%Y %H:%M",
        "%d-%m-%Y %H:%M:%S",
        "%d-%m-%Y %I:%M:%S %p",
        "%d-%m-%Y %I:%M %p",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%m/%d/%Y %H:%M",
        "%m/%d/%Y %H:%M:%S",
    ]
    for fmt in formats:
        try:
            return datetime.strptime(dts, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    raise ValueError(f"Cannot parse timestamp: '{dts}'")


# ── Path parsing ───────────────────────────────────────────────────────────

def extract_equipment_from_path(point_path: str) -> dict:
    """Parse hierarchical point path into equipment metadata.

    Example: \\Hierarchy\\VIBRATION ANALYSIS\\AREA 1\\...\\05GM-108A\\MND H VEL
    """
    parts = [p.strip() for p in point_path.replace("/", "\\").split("\\") if p.strip()]

    result = {
        "full_path": point_path,
        "equipment_id": None,
        "location": None,
        "measurement_point": None,
        "drive_end": None,
        "axis": None,
        "data_type": None,
    }

    if len(parts) >= 2:
        result["measurement_point"] = parts[-1]
        result["location"] = parts[-2]

    if len(parts) >= 3:
        result["equipment_id"] = parts[-3]

    # Parse measurement point: "MND H VEL" → drive_end=MND, axis=H, data_type=VEL
    mp = result["measurement_point"]
    if mp:
        mp_parts = mp.split()
        if len(mp_parts) >= 1:
            result["drive_end"] = mp_parts[0]  # MND, MDE, PND, PDE
        if len(mp_parts) >= 2:
            result["axis"] = mp_parts[1]  # H, V, A
        if len(mp_parts) >= 3:
            result["data_type"] = mp_parts[2]  # VEL, ACC, ENV

    return result


# ── Checksum ───────────────────────────────────────────────────────────────

def compute_checksum(content: str) -> str:
    """SHA-256 hex digest of content."""
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


# ── CSV Parsers ────────────────────────────────────────────────────────────

def parse_overall_csv(content: str) -> list[dict]:
    """Parse an Overall CSV (summary measurements)."""
    reader = csv.DictReader(io.StringIO(content))
    rows = []
    for row in reader:
        try:
            rows.append({
                "point_path": row.get("Point Path", "").strip(),
                "timestamp": _parse_timestamp(row.get("DTS", "")),
                "unit": row.get("Unit", "").strip(),
                "detection": row.get("Detection", "").strip(),
                "value": float(row.get("Value", 0)),
                "channel": int(row.get("Channel", 1)),
            })
        except (ValueError, KeyError) as e:
            logger.warning(f"Skipping row in overall CSV: {e}")
            continue
    return rows


def _find_time_csv_data_start(headers: list[str]) -> int:
    """Return the column index where signal data begins in a time waveform CSV."""
    for i, h in enumerate(headers):
        if h.strip().lower() == "data" or (i >= 10 and not h.strip()):
            return i
    return 10  # default: metadata is first 10 columns


def _detect_data_type_from_unit(unit: str) -> str:
    """Classify a measurement as velocity, acceleration, or envelope from unit string."""
    unit_lower = unit.lower().strip()
    if unit_lower in ("g", "1g", "10g") or (
        "m/s" in unit_lower and ("²" in unit_lower or "2" in unit_lower)
    ):
        return "acceleration"
    if "ge" in unit_lower or "envelope" in unit_lower:
        return "envelope"
    return "velocity"


def _extract_float_signal(row: list[str], data_start: int) -> list[float]:
    """Extract a list of floats from row[data_start:], stopping at non-numeric values."""
    signal: list[float] = []
    for val in row[data_start:]:
        val = val.strip()
        if val:
            try:
                signal.append(float(val))
            except ValueError:
                break
    return signal


def _parse_time_csv_row(row: list[str], data_start: int) -> dict:
    """Parse a single time-waveform CSV data row into a dict. Raises ValueError/IndexError on bad data."""
    point_path = row[0].strip()
    dts = row[1].strip()
    unit = row[2].strip()
    detection = row[3].strip()
    channel = int(row[4]) if row[4].strip() else 1
    samples = int(row[5]) if row[5].strip() else 0
    max_time = float(row[6]) if row[6].strip() else 0
    speed_hz = float(row[7]) if row[7].strip() else 0

    data_type = _detect_data_type_from_unit(unit)
    signal = _extract_float_signal(row, data_start)
    sampling_rate = samples / max_time if max_time > 0 else speed_hz

    return {
        "point_path": point_path,
        "timestamp": _parse_timestamp(dts),
        "unit": unit,
        "detection": detection,
        "channel": channel,
        "samples": samples,
        "max_time": max_time,
        "sampling_rate_hz": sampling_rate,
        "data_type": data_type,
        "signal": signal,
    }


def parse_time_csv(content: str) -> list[dict]:
    """Parse a Time waveform CSV."""
    reader = csv.reader(io.StringIO(content))
    headers = next(reader, [])
    data_start = _find_time_csv_data_start(headers)

    rows = []
    for row in reader:
        if len(row) < data_start + 1:
            continue
        try:
            rows.append(_parse_time_csv_row(row, data_start))
        except (ValueError, IndexError) as e:
            logger.warning(f"Skipping row in time CSV: {e}")
            continue
    return rows


def _find_spectra_csv_data_start(headers: list[str]) -> int:
    """Return the column index where amplitude data begins in a spectra CSV."""
    for i, h in enumerate(headers):
        h_lower = h.strip().lower()
        if h_lower in ("data", "digital"):
            return i + 1
    return 12  # default


def _parse_spectra_csv_row(row: list[str], data_start: int) -> dict:
    """Parse a single spectra CSV data row into a dict. Raises ValueError/IndexError on bad data."""
    point_path = row[0].strip()
    dts = row[1].strip()
    unit = row[2].strip()
    detection = row[3].strip()
    channel = int(row[4]) if row[4].strip() else 1
    lines = int(row[5]) if row[5].strip() else 0
    end_frequency = float(row[6]) if row[6].strip() else 0
    speed_hz = float(row[7]) if row[7].strip() else 0
    amplitudes = _extract_float_signal(row, data_start)

    return {
        "point_path": point_path,
        "timestamp": _parse_timestamp(dts),
        "unit": unit,
        "detection": detection,
        "channel": channel,
        "lines": lines,
        "end_frequency": end_frequency,
        "speed_hz": speed_hz,
        "amplitudes": amplitudes,
    }


def parse_spectra_csv(content: str) -> list[dict]:
    """Parse a Spectra CSV (frequency-domain data)."""
    reader = csv.reader(io.StringIO(content))
    headers = next(reader, [])
    data_start = _find_spectra_csv_data_start(headers)

    rows = []
    for row in reader:
        if len(row) < data_start + 1:
            continue
        try:
            rows.append(_parse_spectra_csv_row(row, data_start))
        except (ValueError, IndexError) as e:
            logger.warning(f"Skipping row in spectra CSV: {e}")
            continue
    return rows


# ── Main ingestion ─────────────────────────────────────────────────────────

def _get_batch_checksum(batch: DataBatch, file_type: str) -> str | None:
    """Return the stored checksum for a given file type from the batch."""
    if file_type == "overall":
        return batch.overall_checksum
    if file_type == "time":
        return batch.time_checksum
    if file_type == "spectra":
        return batch.spectra_checksum
    return None


def _set_batch_checksum(batch: DataBatch, file_type: str, checksum: str) -> None:
    """Set the checksum on the batch for a given file type."""
    if file_type == "overall":
        batch.overall_checksum = checksum
    elif file_type == "time":
        batch.time_checksum = checksum
    elif file_type == "spectra":
        batch.spectra_checksum = checksum


def _ingest_overall_rows(
    db: AsyncSession,
    rows: list[dict],
    asset_id: UUID,
    batch_id: UUID,
) -> int:
    """Insert OverallMeasurement records and return the count inserted."""
    rows_inserted = 0
    for row in rows:
        db.add(OverallMeasurement(
            time=row["timestamp"],
            asset_id=asset_id,
            channel=row["channel"],
            detection=row["detection"],
            value=row["value"],
            unit=row["unit"],
            batch_id=batch_id,
        ))
        rows_inserted += 1
    return rows_inserted


async def _ingest_time_rows(
    db: AsyncSession,
    rows: list[dict],
    asset_id: UUID,
    batch_id: UUID,
) -> int:
    """Insert TimeWaveformMetadata + TimeWaveformData records and return count inserted."""
    rows_inserted = 0
    for row in rows:
        meta = TimeWaveformMetadata(
            asset_id=asset_id,
            channel=row["channel"],
            timestamp=row["timestamp"],
            samples=row["samples"],
            sampling_rate_hz=row["sampling_rate_hz"],
            max_time=row["max_time"],
            data_type=row["data_type"],
            unit=row["unit"],
            batch_id=batch_id,
            checksum=hashlib.sha256(
                str(row["signal"][:10]).encode()
            ).hexdigest()[:16],
        )
        db.add(meta)
        await db.flush()
        db.add(TimeWaveformData(waveform_id=meta.id, signal=row["signal"]))
        rows_inserted += 1
    return rows_inserted


async def _ingest_spectra_rows(
    db: "AsyncSession",
    rows: list[dict],
    asset_id: "UUID",
    batch_id: "UUID",
) -> int:
    """Insert SpectraMeasurement records and return count inserted."""
    rows_inserted = 0
    pending = 0
    for row in rows:
        freq_resolution = (
            row["end_frequency"] / row["lines"] if row["lines"] > 0 else 1.0
        )
        for i, amplitude in enumerate(row["amplitudes"]):
            db.add(SpectraMeasurement(
                time=row["timestamp"],
                asset_id=asset_id,
                channel=row["channel"],
                frequency_hz=i * freq_resolution,
                amplitude=amplitude,
                batch_id=batch_id,
            ))
            pending += 1
            if pending >= 10000:
                await db.flush()
                pending = 0
        rows_inserted += len(row["amplitudes"])
    return rows_inserted


def _detect_measurement_date(file_type: str, file_content: str) -> date:
    """Peek at the first data row to extract the measurement date."""
    try:
        if file_type == "overall":
            rows = parse_overall_csv(file_content)
            if rows:
                return rows[0]["timestamp"].date()
        elif file_type in ("time", "spectra"):
            reader = csv.reader(io.StringIO(file_content))
            next(reader, [])  # skip header
            first_row = next(reader, [])
            if len(first_row) >= 2 and first_row[1].strip():
                return _parse_timestamp(first_row[1]).date()
    except (ValueError, IndexError):
        pass
    return date.today()


def _parse_rows_for_type(file_type: str, file_content: str) -> list[dict]:
    """Parse CSV content into rows based on the detected file type."""
    if file_type == "overall":
        return parse_overall_csv(file_content)
    if file_type == "time":
        return parse_time_csv(file_content)
    if file_type == "spectra":
        return parse_spectra_csv(file_content)
    return []


async def _insert_rows_by_type(
    db: AsyncSession,
    file_type: str,
    rows: list[dict],
    asset_id: UUID,
    batch_id: "UUID",
) -> int:
    """Dispatch row insertion to the appropriate helper based on file type."""
    if file_type == "overall":
        return _ingest_overall_rows(db, rows, asset_id, batch_id)
    if file_type == "time":
        return await _ingest_time_rows(db, rows, asset_id, batch_id)
    if file_type == "spectra":
        return await _ingest_spectra_rows(db, rows, asset_id, batch_id)
    return 0


async def ingest_file(
    db: AsyncSession,
    file_content: str,
    filename: str,
    asset_id: UUID,
    user_id: UUID,
) -> dict:
    """Main entry point: detect type, parse CSV, insert data into DB."""
    file_type = detect_csv_type(file_content)
    checksum = compute_checksum(file_content)
    file_size = len(file_content.encode("utf-8"))

    # Detect measurement date from first data row BEFORE creating batch
    measurement_date = _detect_measurement_date(file_type, file_content)

    # Look for existing batch for this asset + date (reuse if found)
    existing = await db.execute(
        select(DataBatch).where(
            DataBatch.asset_id == asset_id,
            DataBatch.measurement_date == measurement_date,
        )
    )
    batch = existing.scalar_one_or_none()

    if batch is None:
        batch = DataBatch(
            asset_id=asset_id,
            measurement_date=measurement_date,
            source="MANUAL",
            created_by_user_id=user_id,
            status="ingesting",
        )
        db.add(batch)
        await db.flush()

    # Checksum deduplication: skip if identical file already ingested
    if _get_batch_checksum(batch, file_type) == checksum:
        logger.info(f"Duplicate detected for {filename} ({file_type}), skipping ingestion")
        return {
            "batch_id": batch.id,
            "file_type": file_type,
            "status": "duplicate_skipped",
            "rows_inserted": 0,
            "filename": filename,
        }

    _set_batch_checksum(batch, file_type, checksum)
    batch.status = "ingesting"

    # Create ingestion log
    log = IngestionLog(
        batch_id=batch.id,
        user_id=user_id,
        file_type=file_type,
        original_filename=filename,
        file_size_bytes=file_size,
        status="processing",
    )
    db.add(log)
    await db.flush()

    rows_inserted = 0
    rows: list[dict] = []

    try:
        rows = _parse_rows_for_type(file_type, file_content)
        rows_inserted = await _insert_rows_by_type(db, file_type, rows, asset_id, batch.id)

        # Update status
        batch.status = "complete"
        batch.record_count = rows_inserted
        log.rows_parsed = len(rows)
        log.rows_inserted = rows_inserted
        log.status = "success"
        log.completed_at = datetime.now(timezone.utc)

        await db.commit()
        logger.info(f"Ingested {filename}: {file_type}, {rows_inserted} rows")

    except Exception as e:
        batch.status = "failed"
        batch.error_message = str(e)
        log.status = "failed"
        log.error_details = str(e)
        log.completed_at = datetime.now(timezone.utc)
        await db.commit()
        logger.error(f"Ingestion failed for {filename}: {e}")
        raise

    return {
        "batch_id": batch.id,
        "file_type": file_type,
        "status": batch.status,
        "rows_inserted": rows_inserted,
        "filename": filename,
    }


# ── Query helpers ──────────────────────────────────────────────────────────

async def get_ingestion_logs(
    db: AsyncSession,
    limit: int = 50,
) -> list[IngestionLog]:
    """Return recent ingestion logs ordered by date DESC."""
    result = await db.execute(
        select(IngestionLog)
        .order_by(IngestionLog.started_at.desc())
        .limit(limit)
    )
    return list(result.scalars().all())


async def get_data_overview(db: AsyncSession) -> dict:
    """Return high-level data summary for the dashboard."""
    # Total batches
    batch_count = await db.execute(select(func.count(DataBatch.id)))
    total_batches = batch_count.scalar() or 0

    # Batches by status
    status_result = await db.execute(
        select(DataBatch.status, func.count(DataBatch.id))
        .group_by(DataBatch.status)
    )
    batches_by_status = {row[0]: row[1] for row in status_result.all()}

    # Latest ingestion
    latest_result = await db.execute(
        select(func.max(DataBatch.ingested_at))
    )
    latest_ingestion = latest_result.scalar()

    # Total overall measurements
    overall_count = await db.execute(
        select(func.count()).select_from(OverallMeasurement)
    )
    total_overall = overall_count.scalar() or 0

    # Total spectra measurements
    spectra_count = await db.execute(
        select(func.count()).select_from(SpectraMeasurement)
    )
    total_spectra = spectra_count.scalar() or 0

    # Total waveforms
    waveform_count = await db.execute(
        select(func.count(TimeWaveformMetadata.id))
    )
    total_waveforms = waveform_count.scalar() or 0

    return {
        "total_batches": total_batches,
        "total_overall_measurements": total_overall,
        "total_spectra_measurements": total_spectra,
        "total_waveforms": total_waveforms,
        "latest_ingestion": latest_ingestion,
        "batches_by_status": batches_by_status,
    }


# ── Auto-discovery ingestion ───────────────────────────────────────────────

def _collect_unique_point_paths(files: dict[str, str]) -> set[str]:
    """Phase 1: Parse all CSV files and collect the set of unique point paths."""
    unique: set[str] = set()
    parsers = {
        "overall": parse_overall_csv,
        "time": parse_time_csv,
        "spectra": parse_spectra_csv,
    }
    for file_type, content in files.items():
        parser = parsers.get(file_type)
        if parser:
            for row in parser(content):
                unique.add(row["point_path"])
    return unique


async def _discover_equipment_for_paths(
    db: AsyncSession,
    unique_point_paths: set[str],
) -> tuple[dict, dict]:
    """Phase 2: Auto-create equipment hierarchy and return (discovered_equipment, discovered_points)."""
    discovered_equipment: dict = {}
    discovered_points: dict = {}
    for point_path in unique_point_paths:
        try:
            equipment, drive_end, measurement_channel = (
                await discover_and_create_equipment_from_point_path(db, point_path)
            )
            discovered_equipment[equipment.code] = {
                "id": str(equipment.id),
                "name": equipment.name,
                "type": equipment.asset_type,
                "code": equipment.code,
            }
            discovered_points[point_path] = {
                "equipment_id": str(equipment.id),
                "drive_end_id": str(drive_end.id),
                "measurement_channel_id": str(measurement_channel.id),
                "measurement_channel_name": measurement_channel.name,
            }
        except Exception as e:
            logger.warning(f"Failed to discover equipment from '{point_path}': {e}")
    return discovered_equipment, discovered_points


def _group_rows_by_asset(
    file_type: str,
    content: str,
    discovered_points: dict,
) -> dict[str, list[dict]]:
    """Parse a single CSV file and group its rows by measurement-channel asset ID."""
    parsers = {
        "overall": parse_overall_csv,
        "time": parse_time_csv,
        "spectra": parse_spectra_csv,
    }
    parser = parsers.get(file_type)
    if not parser:
        return {}

    equipment_data: dict[str, list[dict]] = {}
    for row in parser(content):
        point_path = row["point_path"]
        if point_path not in discovered_points:
            continue
        asset_id = discovered_points[point_path]["measurement_channel_id"]
        equipment_data.setdefault(asset_id, []).append(row)
    return equipment_data


async def _get_or_create_batch(
    db: AsyncSession,
    asset_id: UUID,
    rows: list[dict],
    user_id: UUID,
) -> "DataBatch":
    """Return an existing DataBatch for asset+date, or create a new AUTO_DISCOVERY one."""
    measurement_date = rows[0]["timestamp"].date() if rows else date.today()
    existing = await db.execute(
        select(DataBatch).where(
            DataBatch.asset_id == asset_id,
            DataBatch.measurement_date == measurement_date,
        )
    )
    batch = existing.scalar_one_or_none()
    if batch is None:
        batch = DataBatch(
            asset_id=asset_id,
            measurement_date=measurement_date,
            source="AUTO_DISCOVERY",
            created_by_user_id=user_id,
            status="ingesting",
        )
        db.add(batch)
        await db.flush()
    batch.status = "ingesting"
    return batch


async def _ingest_asset_file(
    db: AsyncSession,
    file_type: str,
    content: str,
    asset_id_str: str,
    rows: list[dict],
    user_id: UUID,
) -> dict:
    """Ingest rows for a single asset+file_type combination.  Returns a result dict."""
    asset_id = UUID(asset_id_str)
    batch = await _get_or_create_batch(db, asset_id, rows, user_id)

    checksum = compute_checksum(content)
    _set_batch_checksum(batch, file_type, checksum)

    log = IngestionLog(
        batch_id=batch.id,
        user_id=user_id,
        file_type=file_type,
        original_filename=f"{file_type}_auto_discovered.csv",
        file_size_bytes=len(content),
        status="processing",
    )
    db.add(log)
    await db.flush()

    rows_inserted = await _insert_rows_by_type(db, file_type, rows, asset_id, batch.id)

    batch.status = "complete"
    batch.record_count = rows_inserted
    log.rows_parsed = len(rows)
    log.rows_inserted = rows_inserted
    log.status = "success"
    log.completed_at = datetime.now(timezone.utc)

    return {
        "file_type": file_type,
        "asset_id": asset_id_str,
        "batch_id": str(batch.id),
        "rows_inserted": rows_inserted,
        "status": "success",
    }


async def _ingest_file_type_for_all_assets(
    db: AsyncSession,
    file_type: str,
    content: str,
    discovered_points: dict,
    user_id: UUID,
) -> list[dict]:
    """Group rows by asset and ingest each asset's data; return per-asset result list."""
    results: list[dict] = []
    equipment_data = _group_rows_by_asset(file_type, content, discovered_points)

    for asset_id_str, rows in equipment_data.items():
        try:
            result = await _ingest_asset_file(
                db, file_type, content, asset_id_str, rows, user_id
            )
            results.append(result)
        except Exception as e:
            logger.error(
                f"Failed to ingest {file_type} data for asset {asset_id_str}: {e}"
            )
            results.append({
                "file_type": file_type,
                "asset_id": asset_id_str,
                "status": "failed",
                "error": str(e),
            })
    return results


async def ingest_multiple_files_with_auto_discovery(
    db: AsyncSession,
    files: dict[str, str],  # {"overall": content, "time": content, "spectra": content}
    user_id: UUID,
) -> dict:
    """Auto-discover equipment from CSV files and ingest data."""
    logger.info(f"Starting auto-discovery ingestion for {len(files)} files")

    try:
        # Phase 1: collect unique point paths across all uploaded CSVs
        unique_point_paths = _collect_unique_point_paths(files)
        logger.info(f"Found {len(unique_point_paths)} unique Point Paths")

        # Phase 2: create equipment hierarchy for each path
        discovered_equipment, discovered_points = await _discover_equipment_for_paths(
            db, unique_point_paths
        )
        await db.commit()
        logger.info(f"Created {len(discovered_equipment)} equipment records")

        # Phase 3: ingest data files with discovered asset IDs
        ingestion_results: list[dict] = []
        for file_type, content in files.items():
            results = await _ingest_file_type_for_all_assets(
                db, file_type, content, discovered_points, user_id
            )
            ingestion_results.extend(results)

        await db.commit()
        logger.info("Auto-discovery ingestion completed successfully")

        return {
            "status": "success",
            "discovered_equipment": list(discovered_equipment.values()),
            "discovered_points_count": len(discovered_points),
            "ingestion_results": ingestion_results,
        }

    except Exception as e:
        await db.rollback()
        logger.error(f"Auto-discovery ingestion failed: {e}")
        raise
