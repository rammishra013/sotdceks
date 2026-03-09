"""
Vibration analysis endpoints — preview, run, visualisation, comparison.
"""

import csv
import io
import logging
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import delete as sa_delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import create_audit_log, get_current_user, get_db, verify_asset_access
from app.models.analysis import AnalysisSession, BearingAssessment, FaultDiagnosis
from app.models.user import User
from app.schemas.analysis import (
    AnalysisPreviewRequest,
    AnalysisPreviewResponse,
    AnalysisRunRequest,
    AnalysisSessionResponse,
    AnalysisStatusResponse,
    BearingAssessmentResponse,
    CompareRequest,
    CompareResponse,
    CompareSessionSummary,
    ComparisonDataResponse,
    DailyRmsPoint,
    FaultDiagnosisSummary,
    FaultDiagnosisResponse,
    HarmonicDetail,
    KurtogramRequest,
    KurtogramResponse,
    ParameterScore,
    SidebandDetail,
    SpectrogramRequest,
    SpectrogramResponse,
    TimeFftRequest,
    TimeFftResponse,
    WaterfallRequest,
    WaterfallResponse,
    WaveformComparisonResponse,
)
from app.services.baseline_service import select_baseline_and_evaluation
from app.services.bearing_diagnosis_service import run_bearing_diagnosis
from app.services import ai_service as _ai_service
from app.services.analysis_service import (
    compute_fft,
    compute_spectrogram_data,
    compute_kurtogram_data,
    compute_waterfall_data,
    get_waveform,
    get_waveform_by_date,
    get_waveforms_in_range,
)

logger = logging.getLogger(__name__)

router = APIRouter()

_SESSION_NOT_FOUND = "Analysis session not found"

# ── Repeated JSONB key strings extracted for S1192 compliance ──────────────
_KEY_BASELINE_HARMONICS = "baseline_harmonics"
_KEY_EVAL_HARMONICS = "eval_harmonics"
_KEY_BASELINE_SIDEBANDS = "baseline_sidebands"
_KEY_EVAL_SIDEBANDS = "eval_sidebands"
_KEY_TOTAL_ENERGY = "total_energy"
_KEY_HARMONICS = "harmonics"
_KEY_SIDEBANDS = "sidebands"


async def _collect_descendant_ids(db: AsyncSession, asset_id: UUID) -> list[UUID]:
    """Collect asset_id + all descendant IDs (2 levels deep).

    Covers the hierarchy: machine → drive_ends → measurement_channels.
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


# ── Core analysis workflow ────────────────────────────────────────────────

@router.post("/preview", response_model=AnalysisPreviewResponse)
async def analysis_preview(
    payload: AnalysisPreviewRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return a quick baseline-vs-evaluation preview without running a full analysis."""
    result = await select_baseline_and_evaluation(
        db, payload.asset_id, payload.date_from, payload.date_to
    )

    all_dates = [
        DailyRmsPoint(date=d["date"], rms=d["rms"])
        for d in result["all_dates"]
    ]

    return AnalysisPreviewResponse(
        baseline_date=result["baseline_date"],
        baseline_rms=result["baseline_rms"],
        eval_date=result["eval_date"],
        eval_rms=result["eval_rms"],
        all_dates=all_dates,
        total_measurements=result["total_measurements"],
    )


@router.post("/run", response_model=AnalysisSessionResponse, status_code=202)
async def run_analysis(
    payload: AnalysisRunRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create and run a bearing fault diagnosis analysis session."""
    await verify_asset_access(db, user, payload.asset_id)

    bearing_cfg = None
    if payload.bearing_config:
        bearing_cfg = payload.bearing_config.model_dump()

    session = AnalysisSession(
        asset_id=payload.asset_id,
        started_by_user_id=user.id,
        analysis_type=payload.analysis_type,
        status="running",
        algorithm_version="2.0.0",
        config={
            "drive_ends": payload.drive_ends,
            "date_from": payload.date_from.isoformat(),
            "date_to": payload.date_to.isoformat(),
            "bearing_config": bearing_cfg,
            **(payload.config or {}),
        },
    )
    db.add(session)
    await db.flush()

    try:
        if bearing_cfg:
            await run_bearing_diagnosis(
                db,
                session=session,
                asset_id=payload.asset_id,
                date_from=payload.date_from,
                date_to=payload.date_to,
                bearing_config=bearing_cfg,
            )
        else:
            # No bearing config — just mark complete
            session.status = "complete"
            session.completed_at = datetime.now(timezone.utc)

        # Create audit log entry
        await create_audit_log(
            db=db,
            user_id=user.id,
            action="analysis_run",
            entity_type="analysis_session",
            entity_id=session.id,
            metadata={
                "asset_id": str(payload.asset_id),
                "analysis_type": payload.analysis_type,
                "status": session.status,
            },
        )

        await db.commit()

        # Auto-index analysis results into the AI knowledge base (non-blocking)
        try:
            await _ai_service.auto_index_analysis(db, session.id)
            await db.commit()
        except Exception as idx_exc:
            logger.warning("auto_index_analysis failed (non-critical): %s", idx_exc)

    except Exception as e:
        logger.error(f"Analysis failed: {e}", exc_info=True)
        await db.rollback()
        # Re-fetch session in a clean transaction to update its status
        result = await db.execute(
            select(AnalysisSession).where(AnalysisSession.id == session.id)
        )
        failed_session = result.scalar_one_or_none()
        if failed_session:
            failed_session.status = "failed"
            failed_session.completed_at = datetime.now(timezone.utc)
            await db.commit()
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")

    return AnalysisSessionResponse.model_validate(session)


@router.get("/history", response_model=list[AnalysisSessionResponse])
async def analysis_history(
    limit: int = 50,
    offset: int = 0,
    status: str | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List past analysis sessions with optional status filter and pagination."""
    query = (
        select(AnalysisSession)
        .where(AnalysisSession.started_by_user_id == user.id)
    )
    if status:
        query = query.where(AnalysisSession.status == status)
    query = query.order_by(AnalysisSession.created_at.desc()).offset(offset).limit(limit)
    result = await db.execute(query)
    sessions = result.scalars().all()
    return [AnalysisSessionResponse.model_validate(s) for s in sessions]


@router.get("/{analysis_id}", response_model=AnalysisSessionResponse)
async def get_analysis(
    analysis_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve details of a single analysis session."""
    result = await db.execute(
        select(AnalysisSession).where(AnalysisSession.id == analysis_id)
    )
    session = result.scalar_one_or_none()
    if session is None:
        raise HTTPException(status_code=404, detail=_SESSION_NOT_FOUND)
    return AnalysisSessionResponse.model_validate(session)


@router.get("/{analysis_id}/status", response_model=AnalysisStatusResponse)
async def analysis_status(
    analysis_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Poll the status / progress of a running analysis."""
    result = await db.execute(
        select(AnalysisSession).where(AnalysisSession.id == analysis_id)
    )
    session = result.scalar_one_or_none()
    if session is None:
        raise HTTPException(status_code=404, detail=_SESSION_NOT_FOUND)

    progress = 1.0 if session.status == "complete" else 0.0
    return AnalysisStatusResponse(
        id=session.id,
        status=session.status,
        progress=progress,
    )


# ── Visualisation helpers ─────────────────────────────────────────────────

@router.post("/time-fft", response_model=TimeFftResponse)
async def time_fft(
    payload: TimeFftRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Compute and return time-domain waveform + FFT for a given timestamp."""
    all_ids = await _collect_descendant_ids(db, payload.asset_id)
    waveform = None
    for aid in all_ids:
        waveform = await get_waveform(db, aid, payload.timestamp, payload.data_type)
        if waveform:
            break
    if waveform is None:
        raise HTTPException(
            status_code=404,
            detail=f"No {payload.data_type} waveform found at {payload.timestamp}",
        )

    signal = waveform["signal"]
    fs = waveform["sampling_rate"]
    fft_freqs, fft_amps = compute_fft(signal, fs)

    return TimeFftResponse(
        time_data=signal,
        fft_frequencies=fft_freqs,
        fft_amplitudes=fft_amps,
        sampling_rate=fs,
        unit=waveform["unit"] or "",
        data_type=waveform["data_type"] or "",
    )


@router.post("/spectrogram", response_model=SpectrogramResponse)
async def spectrogram_endpoint(
    payload: SpectrogramRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Compute and return spectrogram data."""
    all_ids = await _collect_descendant_ids(db, payload.asset_id)
    waveform = None
    for aid in all_ids:
        waveform = await get_waveform(db, aid, payload.timestamp, payload.data_type)
        if waveform:
            break
    if waveform is None:
        raise HTTPException(
            status_code=404,
            detail=f"No {payload.data_type} waveform found at {payload.timestamp}",
        )

    result = compute_spectrogram_data(
        waveform["signal"],
        waveform["sampling_rate"],
        nperseg=payload.window_size,
        noverlap_frac=payload.overlap,
    )

    return SpectrogramResponse(
        frequencies=result["frequencies"],
        times=result["times"],
        power_matrix=result["power_matrix"],
        sampling_rate=waveform["sampling_rate"],
        unit=waveform["unit"] or "",
    )


@router.post("/waterfall-2d", response_model=WaterfallResponse)
async def waterfall_2d(
    payload: WaterfallRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Compute and return 2-D waterfall plot data."""
    all_ids = await _collect_descendant_ids(db, payload.asset_id)
    waveforms = []
    for aid in all_ids:
        waveforms = await get_waveforms_in_range(
            db, aid, payload.date_from, payload.date_to, payload.data_type
        )
        if waveforms:
            break
    if not waveforms:
        raise HTTPException(
            status_code=404,
            detail="No waveforms found in the specified date range",
        )

    signals = [w["signal"] for w in waveforms]
    rates = [w["sampling_rate"] for w in waveforms]
    timestamps = [w["timestamp"] for w in waveforms]

    result = compute_waterfall_data(signals, rates, timestamps, payload.max_freq)

    return WaterfallResponse(
        frequencies=result["frequencies"],
        timestamps=result["timestamps"],
        amplitudes_matrix=result["amplitudes_matrix"],
        unit=waveforms[0]["unit"] or "",
    )


@router.post("/waterfall-3d", response_model=WaterfallResponse)
async def waterfall_3d(
    payload: WaterfallRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Compute and return 3-D waterfall plot data (same data, different rendering)."""
    return await waterfall_2d(payload, user, db)


@router.post("/kurtogram", response_model=KurtogramResponse)
async def kurtogram_endpoint(
    payload: KurtogramRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Compute and return kurtogram data for bearing fault detection."""
    all_ids = await _collect_descendant_ids(db, payload.asset_id)
    waveform = None
    for aid in all_ids:
        waveform = await get_waveform(db, aid, payload.timestamp, payload.data_type)
        if waveform:
            break
    if waveform is None:
        raise HTTPException(
            status_code=404,
            detail=f"No {payload.data_type} waveform found at {payload.timestamp}",
        )

    result = compute_kurtogram_data(waveform["signal"], waveform["sampling_rate"])

    return KurtogramResponse(
        frequencies=result["frequencies"],
        bandwidth_labels=result["bandwidth_labels"],
        kurtosis_matrix=result["kurtosis_matrix"],
        sampling_rate=waveform["sampling_rate"],
    )


def _build_fault_summaries(diagnoses: list) -> list[FaultDiagnosisSummary]:
    """Build FaultDiagnosisSummary list from a sequence of FaultDiagnosis ORM rows."""
    summaries = []
    for d in diagnoses:
        details = d.details or {}
        summaries.append(FaultDiagnosisSummary(
            fault_code=d.fault_code,
            severity_level=d.severity_level,
            score=d.score,
            recommendation=d.recommendation,
            baseline_total_harmonic_energy=details.get("baseline_harmonics", {}).get("total_energy", 0),
            eval_total_harmonic_energy=details.get("eval_harmonics", {}).get("total_energy", 0),
            baseline_total_sideband_energy=details.get("baseline_sidebands", {}).get("total_energy", 0),
            eval_total_sideband_energy=details.get("eval_sidebands", {}).get("total_energy", 0),
        ))
    return summaries


def _build_harmonics_list(details: dict) -> list[HarmonicDetail]:
    """Build a paired list of HarmonicDetail from baseline/eval harmonics in *details*."""
    b_harm = details.get("baseline_harmonics", {}).get("harmonics", [])
    e_harm = details.get("eval_harmonics", {}).get("harmonics", [])
    harmonics: list[HarmonicDetail] = []
    for i, bh in enumerate(b_harm):
        eh = e_harm[i] if i < len(e_harm) else {}
        harmonics.append(HarmonicDetail(
            harmonic=bh.get("harmonic", i + 1),
            expected_freq=bh.get("expected_freq", 0),
            baseline_actual_freq=bh.get("actual_freq"),
            eval_actual_freq=eh.get("actual_freq"),
            baseline_amplitude=bh.get("amplitude", 0),
            eval_amplitude=eh.get("amplitude", 0),
        ))
    return harmonics


def _build_sidebands_list(details: dict) -> list[SidebandDetail]:
    """Build a paired list of SidebandDetail from baseline/eval sidebands in *details*."""
    b_sb = details.get("baseline_sidebands", {}).get("sidebands", [])
    e_sb = details.get("eval_sidebands", {}).get("sidebands", [])
    sidebands: list[SidebandDetail] = []
    for i, bs in enumerate(b_sb):
        es = e_sb[i] if i < len(e_sb) else {}
        sidebands.append(SidebandDetail(
            harmonic=bs.get("harmonic", i + 1),
            central_freq=bs.get("central_freq", 0),
            baseline_avg_amp=bs.get("avg_amp", 0),
            eval_avg_amp=es.get("avg_amp", 0),
        ))
    return sidebands


def _build_fault_diagnosis_response(d: "FaultDiagnosis") -> "FaultDiagnosisResponse":
    """Assemble a FaultDiagnosisResponse from a single FaultDiagnosis ORM row."""
    details = d.details or {}
    return FaultDiagnosisResponse(
        id=d.id,
        fault_code=d.fault_code,
        severity_level=d.severity_level,
        score=d.score,
        recommendation=d.recommendation,
        harmonics=_build_harmonics_list(details),
        sidebands=_build_sidebands_list(details),
        baseline_total_harmonic_energy=details.get("baseline_harmonics", {}).get("total_energy", 0),
        eval_total_harmonic_energy=details.get("eval_harmonics", {}).get("total_energy", 0),
        baseline_total_sideband_energy=details.get("baseline_sidebands", {}).get("total_energy", 0),
        eval_total_sideband_energy=details.get("eval_sidebands", {}).get("total_energy", 0),
        baseline_kurtogram=details.get("baseline_kurtogram"),
        eval_kurtogram=details.get("eval_kurtogram"),
    )


def _accumulate_comparison_maps(
    d: "FaultDiagnosis",
    fault_types: list,
    harmonics_comparison: dict,
    sidebands_comparison: dict,
    kurtogram_comparison: dict,
) -> None:
    """Accumulate per-fault comparison data into the provided mutable maps."""
    details = d.details or {}
    fault_types.append(d.fault_code)
    harmonics_comparison[d.fault_code] = _build_harmonics_list(details)
    sidebands_comparison[d.fault_code] = _build_sidebands_list(details)
    kurtogram_comparison[d.fault_code] = {
        "baseline": details.get("baseline_kurtogram", {}),
        "eval": details.get("eval_kurtogram", {}),
    }


async def _build_compare_session_summary(
    db: AsyncSession,
    session_id: UUID,
) -> CompareSessionSummary:
    """Load and assemble a CompareSessionSummary for a single analysis session."""
    res = await db.execute(
        select(AnalysisSession).where(AnalysisSession.id == session_id)
    )
    session = res.scalar_one_or_none()
    if session is None:
        raise HTTPException(status_code=404, detail=f"Session {session_id} not found")

    ba_res = await db.execute(
        select(BearingAssessment)
        .where(BearingAssessment.analysis_session_id == session_id)
        .limit(1)
    )
    assessment = ba_res.scalar_one_or_none()

    fd_res = await db.execute(
        select(FaultDiagnosis).where(FaultDiagnosis.analysis_session_id == session_id)
    )
    diagnoses = fd_res.scalars().all()

    params_data = assessment.parameters if assessment else {}
    scores_raw = params_data.get("scores", []) if params_data else []
    parameters = [ParameterScore(**s) for s in scores_raw]
    fault_summaries = _build_fault_summaries(diagnoses)

    return CompareSessionSummary(
        id=session.id,
        asset_id=session.asset_id,
        analysis_type=session.analysis_type,
        status=session.status,
        created_at=session.created_at,
        drive_end=assessment.drive_end if assessment else None,
        overall_score=assessment.overall_score if assessment else 0,
        condition_stage=assessment.condition_stage if assessment else 0,
        condition_label=assessment.condition_label if assessment else "",
        recommendation=assessment.recommendation if assessment else None,
        baseline_date=params_data.get("baseline_date") if params_data else None,
        eval_date=params_data.get("eval_date") if params_data else None,
        baseline_rms=params_data.get("baseline_rms") if params_data else None,
        eval_rms=params_data.get("eval_rms") if params_data else None,
        parameters=parameters,
        fault_diagnoses=fault_summaries,
    )


@router.post("/compare", response_model=CompareResponse)
async def compare_analyses(
    payload: CompareRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Compare results from two analysis sessions side-by-side."""
    summary_a = await _build_compare_session_summary(db, payload.session_id_a)
    summary_b = await _build_compare_session_summary(db, payload.session_id_b)
    return CompareResponse(session_a=summary_a, session_b=summary_b)


# ── Bearing diagnosis result endpoints ───────────────────────────────────

@router.get("/{analysis_id}/bearing-assessment", response_model=list[BearingAssessmentResponse])
async def get_bearing_assessment(
    analysis_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return bearing assessment results for an analysis session."""
    result = await db.execute(
        select(BearingAssessment).where(BearingAssessment.analysis_session_id == analysis_id)
    )
    assessments = result.scalars().all()
    if not assessments:
        raise HTTPException(status_code=404, detail="No bearing assessment found for this session")

    responses = []
    for a in assessments:
        params_data = a.parameters or {}
        scores_raw = params_data.get("scores", [])
        parameters = [ParameterScore(**s) for s in scores_raw]

        responses.append(BearingAssessmentResponse(
            id=a.id,
            drive_end=a.drive_end,
            overall_score=a.overall_score,
            condition_stage=a.condition_stage,
            condition_label=a.condition_label,
            recommendation=a.recommendation,
            parameters=parameters,
            bearing_config=params_data.get("bearing_config"),
            baseline_date=params_data.get("baseline_date"),
            eval_date=params_data.get("eval_date"),
            baseline_rms=params_data.get("baseline_rms"),
            eval_rms=params_data.get("eval_rms"),
            fault_freqs_hz=params_data.get("fault_freqs_hz"),
            # NEW: Enhanced report data
            insights=params_data.get("insights"),
            baseline_envelope_spectrum=params_data.get("baseline_envelope_spectrum"),
            eval_envelope_spectrum=params_data.get("eval_envelope_spectrum"),
            baseline_detected_peaks=params_data.get("baseline_detected_peaks"),
            eval_detected_peaks=params_data.get("eval_detected_peaks"),
            baseline_waveform_info=params_data.get("baseline_waveform_info"),
            eval_waveform_info=params_data.get("eval_waveform_info"),
            baseline_kurtogram_full=params_data.get("baseline_kurtogram_full"),
            eval_kurtogram_full=params_data.get("eval_kurtogram_full"),
        ))
    return responses


@router.get("/{analysis_id}/waveform-comparison", response_model=WaveformComparisonResponse)
async def get_waveform_comparison(
    analysis_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Fetch waveform data for baseline vs current comparison plot."""
    # Get bearing assessment to find baseline and eval dates
    result = await db.execute(
        select(BearingAssessment).where(BearingAssessment.analysis_session_id == analysis_id).limit(1)
    )
    assessment = result.scalar_one_or_none()
    if not assessment:
        raise HTTPException(status_code=404, detail="No bearing assessment found for this session")

    params_data = assessment.parameters or {}
    baseline_date_str = params_data.get("baseline_date")
    eval_date_str = params_data.get("eval_date")
    baseline_wf_info = params_data.get("baseline_waveform_info", {})
    eval_wf_info = params_data.get("eval_waveform_info", {})

    # Check if waveform data is available
    if not (baseline_wf_info.get("has_data") and eval_wf_info.get("has_data")):
        return WaveformComparisonResponse()  # Return empty response

    # Get the session to find asset_id
    session_result = await db.execute(
        select(AnalysisSession).where(AnalysisSession.id == analysis_id)
    )
    session = session_result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail=_SESSION_NOT_FOUND)

    # Parse dates
    from datetime import datetime
    try:
        baseline_date = datetime.fromisoformat(baseline_date_str).date()
        eval_date = datetime.fromisoformat(eval_date_str).date()
    except (ValueError, TypeError):
        logger.warning(f"Invalid date format for analysis {analysis_id}")
        return WaveformComparisonResponse()

    # Fetch waveforms — resolve ACC channel for acceleration data
    from app.services.equipment_discovery_service import resolve_measurement_channels
    channels = await resolve_measurement_channels(db, session.asset_id)
    acc_channel_id = channels.get("ACC", session.asset_id)

    baseline_wf = await get_waveform_by_date(
        db=db,
        asset_id=acc_channel_id,
        target_date=baseline_date,
        data_type="acceleration",
    )
    eval_wf = await get_waveform_by_date(
        db=db,
        asset_id=acc_channel_id,
        target_date=eval_date,
        data_type="acceleration",
    )

    if not baseline_wf or not eval_wf:
        logger.warning(f"Waveform data not found for analysis {analysis_id}")
        return WaveformComparisonResponse()

    return WaveformComparisonResponse(
        baseline_waveform=baseline_wf["signal"],
        eval_waveform=eval_wf["signal"],
        sampling_rate=eval_wf["sampling_rate"],
        baseline_date=baseline_date_str,
        eval_date=eval_date_str,
        data_type=eval_wf["data_type"],
        unit=eval_wf.get("unit", "g"),
    )


@router.get("/{analysis_id}/fault-diagnosis", response_model=list[FaultDiagnosisResponse])
async def get_fault_diagnosis(
    analysis_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return per-fault-type diagnosis results for an analysis session."""
    result = await db.execute(
        select(FaultDiagnosis).where(FaultDiagnosis.analysis_session_id == analysis_id)
    )
    diagnoses = result.scalars().all()
    if not diagnoses:
        raise HTTPException(status_code=404, detail="No fault diagnosis found for this session")

    return [_build_fault_diagnosis_response(d) for d in diagnoses]


@router.get("/{analysis_id}/comparison-data", response_model=ComparisonDataResponse)
async def get_comparison_data(
    analysis_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return structured comparison data for frontend charts."""
    # Fetch assessment for dates
    assess_result = await db.execute(
        select(BearingAssessment).where(BearingAssessment.analysis_session_id == analysis_id).limit(1)
    )
    assessment = assess_result.scalar_one_or_none()

    # Fetch fault diagnosis
    diag_result = await db.execute(
        select(FaultDiagnosis).where(FaultDiagnosis.analysis_session_id == analysis_id)
    )
    diagnoses = diag_result.scalars().all()
    if not diagnoses:
        raise HTTPException(status_code=404, detail="No comparison data found")

    fault_types: list = []
    harmonics_comparison: dict = {}
    sidebands_comparison: dict = {}
    kurtogram_comparison: dict = {}

    for d in diagnoses:
        _accumulate_comparison_maps(
            d, fault_types, harmonics_comparison, sidebands_comparison, kurtogram_comparison
        )

    params_data = assessment.parameters if assessment else {}
    return ComparisonDataResponse(
        fault_types=fault_types,
        harmonics_comparison=harmonics_comparison,
        sidebands_comparison=sidebands_comparison,
        kurtogram_comparison=kurtogram_comparison,
        baseline_date=params_data.get("baseline_date"),
        eval_date=params_data.get("eval_date"),
    )


# ── Export ────────────────────────────────────────────────────────────────

@router.get("/{analysis_id}/export-csv")
async def export_analysis_csv(
    analysis_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Export bearing assessment data as CSV."""
    # Load session
    sess_res = await db.execute(
        select(AnalysisSession).where(AnalysisSession.id == analysis_id)
    )
    session = sess_res.scalar_one_or_none()
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")

    # Load assessments
    ba_res = await db.execute(
        select(BearingAssessment).where(BearingAssessment.analysis_session_id == analysis_id)
    )
    assessments = ba_res.scalars().all()

    # Load fault diagnoses
    fd_res = await db.execute(
        select(FaultDiagnosis).where(FaultDiagnosis.analysis_session_id == analysis_id)
    )
    diagnoses = fd_res.scalars().all()

    output = io.StringIO()
    writer = csv.writer(output)

    # Assessment section
    writer.writerow(["=== Bearing Assessment ==="])
    writer.writerow([
        "Drive End", "Overall Score", "Condition Stage", "Condition Label", "Recommendation",
    ])
    for a in assessments:
        writer.writerow([
            a.drive_end, a.overall_score, a.condition_stage, a.condition_label, a.recommendation,
        ])

    writer.writerow([])

    # Parameters section
    if assessments:
        writer.writerow(["=== Parameter Scores ==="])
        writer.writerow([
            "Drive End", "Parameter ID", "Name", "Weightage",
            "Baseline Value", "Eval Value", "Variance %", "Severity", "Score",
        ])
        for a in assessments:
            params = a.parameters or {}
            for s in params.get("scores", []):
                writer.writerow([
                    a.drive_end, s.get("id"), s.get("name"), s.get("weightage"),
                    s.get("baseline_value"), s.get("eval_value"),
                    s.get("variance_pct"), s.get("severity_level"), s.get("score"),
                ])

    writer.writerow([])

    # Fault diagnosis section
    writer.writerow(["=== Fault Diagnosis ==="])
    writer.writerow([
        "Fault Code", "Severity Level", "Score", "Recommendation",
        "Baseline Harmonic Energy", "Eval Harmonic Energy",
        "Baseline Sideband Energy", "Eval Sideband Energy",
    ])
    for d in diagnoses:
        details = d.details or {}
        writer.writerow([
            d.fault_code, d.severity_level, d.score, d.recommendation,
            details.get("baseline_harmonics", {}).get("total_energy", 0),
            details.get("eval_harmonics", {}).get("total_energy", 0),
            details.get("baseline_sidebands", {}).get("total_energy", 0),
            details.get("eval_sidebands", {}).get("total_energy", 0),
        ])

    output.seek(0)
    filename = f"analysis_{str(analysis_id)[:8]}_{datetime.now().strftime('%Y%m%d')}.csv"
    return StreamingResponse(
        output,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ── Batch analysis ────────────────────────────────────────────────────────

@router.post("/batch-run", response_model=list[AnalysisSessionResponse], status_code=202)
async def batch_run_analysis(
    payload: list[AnalysisRunRequest],
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Run multiple analysis sessions in batch."""
    if len(payload) > 10:
        raise HTTPException(status_code=400, detail="Maximum 10 sessions per batch")

    results = []
    for req in payload:
        bearing_cfg = None
        if req.bearing_config:
            bearing_cfg = req.bearing_config.model_dump()

        session = AnalysisSession(
            asset_id=req.asset_id,
            started_by_user_id=user.id,
            analysis_type=req.analysis_type,
            status="running",
            algorithm_version="2.0.0",
            config={
                "drive_ends": req.drive_ends,
                "date_from": req.date_from.isoformat(),
                "date_to": req.date_to.isoformat(),
                "bearing_config": bearing_cfg,
                **(req.config or {}),
            },
        )
        db.add(session)
        await db.flush()

        try:
            if bearing_cfg:
                await run_bearing_diagnosis(
                    db,
                    session=session,
                    asset_id=req.asset_id,
                    date_from=req.date_from,
                    date_to=req.date_to,
                    bearing_config=bearing_cfg,
                )
            else:
                session.status = "complete"
                session.completed_at = datetime.now(timezone.utc)
        except Exception as e:
            logger.error(f"Batch analysis failed for asset {req.asset_id}: {e}")
            session.status = "failed"
            session.completed_at = datetime.now(timezone.utc)

        results.append(session)

    await db.commit()
    return [AnalysisSessionResponse.model_validate(s) for s in results]


# ── Delete ────────────────────────────────────────────────────────────────

@router.delete("/{analysis_id}", status_code=204)
async def delete_analysis(
    analysis_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete an analysis session and all related data (assessments, diagnoses, reports)."""
    result = await db.execute(
        select(AnalysisSession).where(AnalysisSession.id == analysis_id)
    )
    session = result.scalar_one_or_none()
    if session is None:
        raise HTTPException(status_code=404, detail=_SESSION_NOT_FOUND)

    if session.started_by_user_id != user.id:
        raise HTTPException(status_code=403, detail="You can only delete your own analyses")

    # Delete related records
    from app.models.report import Report
    await db.execute(sa_delete(BearingAssessment).where(BearingAssessment.analysis_session_id == analysis_id))
    await db.execute(sa_delete(FaultDiagnosis).where(FaultDiagnosis.analysis_session_id == analysis_id))
    await db.execute(sa_delete(Report).where(Report.analysis_session_id == analysis_id))
    await db.execute(sa_delete(AnalysisSession).where(AnalysisSession.id == analysis_id))
    await db.commit()
