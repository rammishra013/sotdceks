"""
Report generation orchestration service.

Fetches analysis results from DB, generates comparison plots and PDF report,
uploads to MinIO, and creates a Report record.
"""

import logging
import os
import tempfile
from datetime import date as Date
from uuid import UUID

import numpy as np
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.storage import get_presigned_url, upload_file
from app.models.analysis import (
    AnalysisSession,
    BearingAssessment,
    DerivedFeature,
    FaultDiagnosis,
)
from app.models.asset import Asset
from app.models.report import Report
from app.services import plot_service
from app.services import ai_service
from app.services.analysis_service import get_waveform_by_date
from app.services.pdf_service import PDFReportBuilder

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Text generation helpers (deterministic — no AI call needed)
# ---------------------------------------------------------------------------

_FAULT_COMPONENT_MAP = {
    "BPFO": "outer race",
    "BPFI": "inner race",
    "BSF": "rolling element",
    "FTF": "cage / retainer",
}


def _generate_observations(
    scores: list[dict],
    drive_end: str,
) -> str:
    """Generate observations text from parameter scores (HIGH/CRITICAL only)."""
    lines: list[str] = []
    for p in scores:
        severity = p.get("severity_level", 1)
        if severity < 3:
            continue
        name = p.get("name", "Unknown")
        baseline = p.get("baseline_value", 0)
        current = p.get("eval_value", 0)
        variance = p.get("variance_pct", 0)
        risk = "HIGH" if severity == 3 else "CRITICAL"
        lines.append(
            f"{name} ({drive_end}): {risk} — baseline {baseline:.4f} → current {current:.4f} "
            f"({variance:+.1f}% increase)"
        )
    if not lines:
        lines.append(f"All parameters for {drive_end} are within acceptable limits.")
    return "\n".join(lines)


def _generate_analysis(
    scores: list[dict],
    fault_diagnoses: list,
    drive_end: str,
) -> str:
    """Generate analysis text mapping elevated faults to bearing components."""
    lines: list[str] = []
    elevated = [p for p in scores if p.get("severity_level", 1) >= 3]
    if not elevated:
        lines.append(f"No significant fault signatures detected for {drive_end}.")
        return "\n".join(lines)

    for fd in fault_diagnoses:
        code = fd.fault_code
        details = fd.details or {}
        component = _FAULT_COMPONENT_MAP.get(code, code)
        bl_energy = details.get("baseline_harmonics", {}).get("total_energy", 0)
        ev_energy = details.get("eval_harmonics", {}).get("total_energy", 0)
        if ev_energy > bl_energy and bl_energy > 0:
            pct = (ev_energy - bl_energy) / bl_energy * 100
            lines.append(
                f"{code} ({component}): harmonic energy increased by {pct:.1f}% "
                f"indicating potential {component} damage"
            )
    if not lines:
        lines.append(
            f"Elevated parameters detected for {drive_end} but no dominant "
            f"fault frequency pattern identified."
        )
    return "\n".join(lines)


def _generate_recommendations(overall_score: float) -> str:
    """Generate maintenance recommendation based on overall score."""
    if overall_score <= 10:
        return (
            "ROUTINE: Continue standard monitoring schedule.\n"
            "No immediate maintenance action required.\n"
            "Next assessment recommended per regular interval."
        )
    elif overall_score <= 20:
        return (
            "PLANNED: Schedule bearing replacement within 4 weeks.\n"
            "Increase monitoring frequency to bi-weekly.\n"
            "Prepare replacement parts and schedule downtime window."
        )
    elif overall_score <= 30:
        return (
            "URGENT: Schedule bearing replacement within 2 weeks.\n"
            "Increase monitoring to weekly or more frequent.\n"
            "Ensure spare parts are available for immediate replacement."
        )
    else:
        return (
            "IMMEDIATE: Stop equipment and replace bearing as soon as possible.\n"
            "Critical condition — risk of catastrophic failure.\n"
            "Implement emergency maintenance procedure."
        )


# ---------------------------------------------------------------------------
# Private helpers for generate_report
# ---------------------------------------------------------------------------

async def _load_analysis_session(db: AsyncSession, analysis_session_id: UUID):
    """Load AnalysisSession with all required relationships and validate it.

    Returns (session, assessment) or raises ValueError.
    """
    result = await db.execute(
        select(AnalysisSession)
        .options(
            selectinload(AnalysisSession.asset).selectinload(Asset.parent).selectinload(Asset.parent),
            selectinload(AnalysisSession.bearing_assessments),
            selectinload(AnalysisSession.fault_diagnoses),
            selectinload(AnalysisSession.derived_features),
            selectinload(AnalysisSession.started_by),
        )
        .where(AnalysisSession.id == analysis_session_id)
    )
    session = result.scalar_one_or_none()

    if session is None:
        raise ValueError(f"Analysis session {analysis_session_id} not found")
    if session.status != "complete":
        raise ValueError(f"Analysis session is not complete (status: {session.status})")

    assessment = session.bearing_assessments[0] if session.bearing_assessments else None
    if assessment is None:
        raise ValueError("No bearing assessment found for this analysis session")

    return session, assessment


def _extract_equipment_info(session, assessment) -> tuple[dict, str, str, str]:
    """Extract equipment metadata from asset hierarchy.

    Returns (equipment_info, equipment_name, drive_end, params_data).
    """
    params_data = assessment.parameters or {}
    baseline_date = params_data.get("baseline_date", "")
    eval_date = params_data.get("eval_date", "")

    asset = session.asset
    drive_end_asset = asset
    machine_asset = asset.parent if asset else None
    location_asset = machine_asset.parent if machine_asset else None

    if machine_asset:
        equipment_name = machine_asset.name
    elif asset:
        equipment_name = asset.name
    else:
        equipment_name = "Unknown Equipment"
    if location_asset:
        location = location_asset.name
    elif machine_asset:
        location = machine_asset.name
    else:
        location = ""
    drive_end = assessment.drive_end or (drive_end_asset.name if drive_end_asset else equipment_name)

    equipment_info = {
        "name": equipment_name,
        "location": location,
        "bearing_position": drive_end,
        "assessment_date": str(eval_date),
        "baseline_date": str(baseline_date),
    }
    return equipment_info, equipment_name, drive_end, params_data


def _extract_fault_energies(session) -> tuple[dict, dict, dict, dict]:
    """Extract harmonic and sideband energies from FaultDiagnosis records.

    Returns (baseline_harmonics, eval_harmonics, baseline_sidebands, eval_sidebands).
    """
    baseline_harmonics: dict[str, float] = {}
    eval_harmonics: dict[str, float] = {}
    baseline_sidebands: dict[str, float] = {}
    eval_sidebands: dict[str, float] = {}

    for fd in session.fault_diagnoses:
        details = fd.details or {}
        code = fd.fault_code
        baseline_harmonics[code] = details.get("baseline_harmonics", {}).get("total_energy", 0.0)
        eval_harmonics[code] = details.get("eval_harmonics", {}).get("total_energy", 0.0)
        baseline_sidebands[code] = details.get("baseline_sidebands", {}).get("total_energy", 0.0)
        eval_sidebands[code] = details.get("eval_sidebands", {}).get("total_energy", 0.0)

    return baseline_harmonics, eval_harmonics, baseline_sidebands, eval_sidebands


def _extract_time_domain_stats(session) -> tuple[dict, dict]:
    """Extract baseline and evaluation time-domain stats from DerivedFeature records."""
    baseline_td: dict[str, float] = {}
    eval_td: dict[str, float] = {}

    for df in session.derived_features:
        name = df.feature_name
        if name.startswith("baseline_"):
            key = name.replace("baseline_", "")
            if key == "kurtosis_value":
                key = "kurtosis"
            baseline_td[key] = df.feature_value
        elif name.startswith("evaluation_"):
            key = name.replace("evaluation_", "")
            if key == "kurtosis_value":
                key = "kurtosis"
            eval_td[key] = df.feature_value

    return baseline_td, eval_td


def _generate_kurtogram_plot(kurtogram_data: dict, fault_freqs_hz: dict, drive_end: str, label: str) -> bytes | None:
    """Generate a single kurtogram heatmap image. Returns image bytes or None on failure."""
    if not (kurtogram_data.get("kurtosis_matrix") and kurtogram_data.get("frequencies")):
        return None
    try:
        k_matrix = np.array(kurtogram_data["kurtosis_matrix"])
        max_kurtosis = float(np.max(k_matrix))
        max_idx = np.unravel_index(np.argmax(k_matrix), k_matrix.shape)
        freqs = kurtogram_data["frequencies"]
        bw_labels = kurtogram_data["bandwidth_labels"]
        optimal_level = max_idx[0] if max_idx[0] < len(bw_labels) else 0
        optimal_freq = freqs[max_idx[1]] if max_idx[1] < len(freqs) else 0
        optimal_bw = bw_labels[optimal_level] if optimal_level < len(bw_labels) else "N/A"
        decomp_levels = list(range(len(k_matrix)))
        return plot_service.generate_kurtogram_heatmap(
            kurtogram_matrix=k_matrix,
            center_freqs=freqs,
            decomp_levels=decomp_levels,
            fault_freqs_hz=fault_freqs_hz,
            optimal_freq=optimal_freq,
            optimal_bw=optimal_bw,
            max_kurtosis=max_kurtosis,
            drive_end=drive_end,
            label=label,
        )
    except Exception as e:
        logger.warning(f"Failed to generate {label} kurtogram heatmap: {e}")
        return None


async def _add_waveform_plot(
    db: AsyncSession,
    session,
    baseline_wf_info: dict,
    eval_wf_info: dict,
    baseline_date: str,
    eval_date: str,
    drive_end: str,
    plot_images: dict,
) -> None:
    """Generate waveform comparison plot and add to plot_images if data available."""
    if not (baseline_wf_info.get("has_data") and eval_wf_info.get("has_data")):
        return
    try:
        if not (baseline_date and eval_date):
            logger.warning(f"Missing baseline or eval date for {drive_end} waveform comparison")
            return
        from datetime import date as Date
        baseline_date_obj = Date.fromisoformat(str(baseline_date))
        eval_date_obj = Date.fromisoformat(str(eval_date))
        from app.services.equipment_discovery_service import resolve_measurement_channels
        channels = await resolve_measurement_channels(db, session.asset_id)
        acc_channel_id = channels.get("ACC", session.asset_id)
        baseline_waveform = await get_waveform_by_date(db, acc_channel_id, baseline_date_obj, "acceleration")
        eval_waveform = await get_waveform_by_date(db, acc_channel_id, eval_date_obj, "acceleration")
        if baseline_waveform and eval_waveform:
            plot_images["waveform_comparison"] = plot_service.generate_waveform_overlay_plot(
                baseline_waveform=baseline_waveform["signal"],
                eval_waveform=eval_waveform["signal"],
                sampling_rate=eval_waveform["sampling_rate"],
                drive_end=drive_end,
            )
            logger.info(f"Generated waveform comparison plot for {drive_end}")
        else:
            logger.warning(
                f"Waveform data not found for {drive_end} via ACC channel {acc_channel_id} "
                f"(baseline: {baseline_waveform is not None}, eval: {eval_waveform is not None})"
            )
    except ValueError as e:
        logger.warning(f"Failed to parse dates for waveform comparison: {e}")
    except Exception as e:
        logger.warning(f"Failed to generate waveform comparison plot: {e}")


def _add_kurtogram_plots(
    params_data: dict,
    fault_freqs_hz: dict,
    drive_end: str,
    plot_images: dict,
) -> None:
    """Generate baseline and eval kurtogram plots and add to plot_images."""
    baseline_kurtogram_full = params_data.get("baseline_kurtogram_full", {})
    eval_kurtogram_full = params_data.get("eval_kurtogram_full", {})
    baseline_kurt_img = _generate_kurtogram_plot(baseline_kurtogram_full, fault_freqs_hz, drive_end, "Baseline")
    if baseline_kurt_img is not None:
        plot_images["baseline_kurtogram"] = baseline_kurt_img
        logger.info(f"Generated baseline kurtogram heatmap for {drive_end}")
    eval_kurt_img = _generate_kurtogram_plot(eval_kurtogram_full, fault_freqs_hz, drive_end, "Current")
    if eval_kurt_img is not None:
        plot_images["current_kurtogram"] = eval_kurt_img
        logger.info(f"Generated evaluation kurtogram heatmap for {drive_end}")


async def _generate_report_plots(
    db: AsyncSession,
    session,
    params_data: dict,
    drive_end: str,
    fault_freqs_hz: dict,
    baseline_harmonics: dict,
    eval_harmonics: dict,
    baseline_sidebands: dict,
    eval_sidebands: dict,
    baseline_td: dict,
    eval_td: dict,
) -> dict[str, bytes]:
    """Generate all comparison plots for the report. Returns dict of image bytes."""
    plot_images: dict[str, bytes] = {}

    try:
        plot_images["harmonic"] = plot_service.generate_harmonic_comparison_plot(
            baseline_harmonics, eval_harmonics, drive_end
        )
    except Exception as e:
        logger.warning("Failed to generate harmonic plot: %s", e)

    try:
        plot_images["sideband"] = plot_service.generate_sideband_comparison_plot(
            baseline_sidebands, eval_sidebands, drive_end
        )
    except Exception as e:
        logger.warning("Failed to generate sideband plot: %s", e)

    if baseline_td and eval_td:
        try:
            plot_images["time_domain"] = plot_service.generate_time_domain_comparison_plot(
                baseline_td, eval_td, drive_end
            )
        except Exception as e:
            logger.warning("Failed to generate time-domain plot: %s", e)

    # Envelope spectrum plots
    baseline_env_spectrum = params_data.get("baseline_envelope_spectrum", {})
    eval_env_spectrum = params_data.get("eval_envelope_spectrum", {})
    baseline_detected_peaks = params_data.get("baseline_detected_peaks", {})
    eval_detected_peaks = params_data.get("eval_detected_peaks", {})
    baseline_date = params_data.get("baseline_date", "")
    eval_date = params_data.get("eval_date", "")
    baseline_value = params_data.get("baseline_rms")
    eval_value = params_data.get("eval_rms")

    if baseline_env_spectrum.get("frequencies") and baseline_env_spectrum.get("spectrum"):
        try:
            plot_images["baseline_envelope_spectrum"] = plot_service.generate_envelope_spectrum_plot(
                env_freqs=baseline_env_spectrum["frequencies"],
                env_amps=baseline_env_spectrum["spectrum"],
                fault_freqs_hz=fault_freqs_hz,
                detected_peaks=baseline_detected_peaks,
                drive_end=drive_end,
                label="Baseline (Min)",
                value=baseline_value,
                dts=baseline_date,
            )
            logger.info(f"Generated baseline envelope spectrum plot for {drive_end}")
        except Exception as e:
            logger.warning(f"Failed to generate baseline envelope spectrum plot: {e}")

    if eval_env_spectrum.get("frequencies") and eval_env_spectrum.get("spectrum"):
        try:
            plot_images["eval_envelope_spectrum"] = plot_service.generate_envelope_spectrum_plot(
                env_freqs=eval_env_spectrum["frequencies"],
                env_amps=eval_env_spectrum["spectrum"],
                fault_freqs_hz=fault_freqs_hz,
                detected_peaks=eval_detected_peaks,
                drive_end=drive_end,
                label="Rank 1 (Current)",
                value=eval_value,
                dts=eval_date,
            )
            logger.info(f"Generated evaluation envelope spectrum plot for {drive_end}")
        except Exception as e:
            logger.warning(f"Failed to generate evaluation envelope spectrum plot: {e}")

    # Waveform comparison plot
    baseline_wf_info = params_data.get("baseline_waveform_info", {})
    eval_wf_info = params_data.get("eval_waveform_info", {})
    await _add_waveform_plot(db, session, baseline_wf_info, eval_wf_info, baseline_date, eval_date, drive_end, plot_images)

    # Kurtogram heatmaps
    _add_kurtogram_plots(params_data, fault_freqs_hz, drive_end, plot_images)

    return plot_images


def _upload_pdf_to_minio(pdf_bytes: bytes, analysis_session_id: UUID, equipment_name: str) -> str:
    """Write PDF to a temp file, upload to MinIO, and return the object_name."""
    safe_name = equipment_name.replace(" ", "_").replace("/", "_")
    object_name = f"reports/{analysis_session_id}/{safe_name}_Report.pdf"

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        tmp.write(pdf_bytes)
        tmp_path = tmp.name

    try:
        upload_file(
            file_path=tmp_path,
            object_name=object_name,
            extra_args={"ContentType": "application/pdf"},
        )
    finally:
        os.unlink(tmp_path)

    return object_name


# ---------------------------------------------------------------------------
# Main report generation
# ---------------------------------------------------------------------------

async def generate_report(
    db: AsyncSession,
    analysis_session_id: UUID,
    user_id: UUID,
) -> Report:
    """Generate a bearing condition PDF report for a completed analysis session.

    1. Load session + bearing assessment + fault diagnosis + derived features
    2. Extract equipment info, parameters, harmonic/sideband energy
    3. Generate comparison plots (matplotlib)
    4. Render PDF (ReportLab)
    5. Upload to MinIO
    6. Create Report record in DB
    """

    # 1. Load analysis session with all relationships
    session, assessment = await _load_analysis_session(db, analysis_session_id)

    # 2. Extract equipment info, scores, and fault energies via helpers
    equipment_info, equipment_name, drive_end, params_data = _extract_equipment_info(session, assessment)
    scores = params_data.get("scores", [])
    fault_freqs_hz = params_data.get("fault_freqs_hz", {})

    baseline_harmonics, eval_harmonics, baseline_sidebands, eval_sidebands = _extract_fault_energies(session)
    baseline_td, eval_td = _extract_time_domain_stats(session)

    # 3. Generate all comparison plots
    plot_images = await _generate_report_plots(
        db, session, params_data, drive_end, fault_freqs_hz,
        baseline_harmonics, eval_harmonics, baseline_sidebands, eval_sidebands,
        baseline_td, eval_td,
    )

    # 4. Extract AI-generated insights (stored in JSONB); fall back if missing
    insights = params_data.get("insights", {})
    observations_text = insights.get("observations", "") or _generate_observations(scores, drive_end)
    analysis_text = insights.get("analysis", "") or _generate_analysis(scores, session.fault_diagnoses, drive_end)
    recommendations_text = (
        insights.get("recommendations", "") or _generate_recommendations(assessment.overall_score or 0.0)
    )
    logger.info(f"Using insights for {drive_end} PDF report (stored: {bool(insights)})")

    # 5. Extract analyst name and analysis datetime
    analyst_name = ""
    if session.started_by:
        analyst_name = session.started_by.full_name or session.started_by.email or ""
    analysis_datetime = ""
    if session.completed_at:
        analysis_datetime = session.completed_at.strftime("%Y-%m-%d %H:%M:%S")
    elif session.created_at:
        analysis_datetime = session.created_at.strftime("%Y-%m-%d %H:%M:%S")

    # 6. Build PDF
    builder = PDFReportBuilder()
    pdf_bytes = builder.build(
        equipment_info=equipment_info,
        parameters=scores,
        overall_score=assessment.overall_score or 0.0,
        condition_stage=assessment.condition_stage or 1,
        condition_label=assessment.condition_label or "Unknown",
        recommendation=assessment.recommendation or "No recommendation available.",
        fault_freqs_hz=fault_freqs_hz,
        plot_images=plot_images,
        observations_text=observations_text,
        analysis_text=analysis_text,
        recommendations_text=recommendations_text,
        analyst_name=analyst_name,
        analysis_datetime=analysis_datetime,
    )

    # 7. Upload to MinIO
    object_name = _upload_pdf_to_minio(pdf_bytes, analysis_session_id, equipment_name)
    logger.info("Report uploaded: %s (%d bytes)", object_name, len(pdf_bytes))

    # 8. Create Report record
    report = Report(
        analysis_session_id=analysis_session_id,
        generated_by=user_id,
        format="pdf",
        status="complete",
        storage_path=object_name,
        file_size_bytes=len(pdf_bytes),
    )
    db.add(report)
    await db.flush()
    await db.refresh(report)

    # Auto-index analysis data into RAG vector store for AI agent
    try:
        await ai_service.auto_index_analysis(db, analysis_session_id)
    except Exception as e:
        logger.warning("Auto-index failed (non-fatal): %s", e)

    return report


# ---------------------------------------------------------------------------
# Query helpers
# ---------------------------------------------------------------------------

async def list_reports(
    db: AsyncSession,
    analysis_session_id: UUID | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[Report], int]:
    """List reports with optional filtering."""
    query = select(Report).order_by(Report.created_at.desc())

    if analysis_session_id:
        query = query.where(
            Report.analysis_session_id == analysis_session_id
        )

    count_result = await db.execute(
        select(func.count()).select_from(query.subquery())
    )
    total = count_result.scalar_one()

    data_result = await db.execute(query.limit(limit).offset(offset))
    reports = list(data_result.scalars().all())

    return reports, total


async def get_report(db: AsyncSession, report_id: UUID) -> Report | None:
    """Get a single report by ID."""
    result = await db.execute(select(Report).where(Report.id == report_id))
    return result.scalar_one_or_none()


async def get_report_download_url(
    db: AsyncSession, report_id: UUID
) -> str | None:
    """Get a presigned download URL for a report."""
    report = await get_report(db, report_id)
    if report is None or report.storage_path is None:
        return None
    return get_presigned_url(report.storage_path)
