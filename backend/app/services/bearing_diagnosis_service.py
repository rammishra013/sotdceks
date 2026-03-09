"""
Bearing fault diagnosis service — full pipeline from baseline/eval selection
through harmonic analysis, sideband analysis, kurtogram, scoring (A–J),
condition staging, and result persistence.
"""

import json
import logging
from datetime import date, datetime, timezone
from pathlib import Path
from uuid import UUID

import numpy as np
from sqlalchemy.ext.asyncio import AsyncSession

from sqlalchemy import select as sa_select

from app.models.analysis import (
    AnalysisSession,
    BearingAssessment,
    DerivedFeature,
    FaultDiagnosis,
)
from app.models.asset import Asset
from app.services.baseline_service import select_baseline_and_evaluation
from app.services.equipment_discovery_service import resolve_measurement_channels
from app.services.analysis_service import (
    compute_fft,
    compute_kurtogram_data,
    compute_time_domain_features,
    detect_fault_harmonics,
    analyze_fault_sidebands,
    analyze_kurtosis_at_fault_freqs,
    get_overall_measurement_by_date,
    get_waveform_by_date,
)
from app.services.spectrum_analysis_service import (
    extract_envelope_spectrum,
    detect_fault_harmonics_advanced,
    calculate_harmonic_energy,
    calculate_sideband_energy,
)
from app.services.report_insights_service import generate_complete_insights

logger = logging.getLogger(__name__)


# ── Helper functions ───────────────────────────────────────────────────────

def _sanitize_array(arr: np.ndarray) -> list[float]:
    """Convert numpy array to list, replacing NaN/Inf with 0.0 for JSON safety."""
    arr_clean = np.nan_to_num(arr, nan=0.0, posinf=0.0, neginf=0.0)
    return arr_clean.tolist()


# ── Load scoring rules at module level ───────────────────────────────────

_RULES_PATH = Path(__file__).resolve().parent.parent / "data" / "bearing_fault_diagnosis_logic.json"

with open(_RULES_PATH) as _f:
    SCORING_RULES = json.load(_f)["diagnosis_system"]

_PARAM_RULES = {p["id"]: p for p in SCORING_RULES["parameters"]}

CONDITION_STAGES = [
    {"min": 0, "max": 10, "stage": 1, "label": "Good"},
    {"min": 11, "max": 20, "stage": 2, "label": "Fair"},
    {"min": 21, "max": 30, "stage": 3, "label": "Poor"},
    {"min": 31, "max": 100, "stage": 4, "label": "Critical"},
]


# ── Helpers ──────────────────────────────────────────────────────────────

def _compute_variance_pct(baseline_val: float, eval_val: float) -> float:
    """Compute percentage variance: (eval - baseline) / baseline * 100."""
    if baseline_val == 0:
        return 0.0 if eval_val == 0 else 999.0
    return abs(eval_val - baseline_val) / abs(baseline_val) * 100


def _score_parameter(param_id: str, variance_pct: float) -> dict:
    """Score a single parameter based on its variance % and the scoring rules.

    Returns {id, name, weightage, variance_pct, severity_level, score, code}.
    """
    rule = _PARAM_RULES.get(param_id)
    if rule is None:
        return {"id": param_id, "severity_level": 0, "score": 0.0}

    # Parameters H has different thresholds
    if param_id == "H":
        thresholds = [(10, 1), (20, 2), (30, 3), (40, 4)]
    else:
        thresholds = [(20, 0), (50, 1), (100, 2), (150, 3), (999999, 4)]

    severity = 0
    for thr, lvl in thresholds:
        if variance_pct > thr:
            severity = lvl

    # Find corresponding score from rules
    score = 0.0
    for sl in rule["severity_levels"]:
        if sl["level"] == severity:
            score = sl["score"]
            break

    return {
        "id": param_id,
        "name": rule["name"],
        "weightage": rule["weightage"],
        "variance_pct": round(variance_pct, 2),
        "severity_level": severity,
        "score": score,
        "code": f"{param_id}{severity}" if severity > 0 else f"{param_id}0",
    }


def _determine_condition(total_score: float) -> dict:
    """Determine condition stage from total weighted score."""
    for cs in CONDITION_STAGES:
        if cs["min"] <= total_score <= cs["max"]:
            return {"stage": cs["stage"], "label": cs["label"]}
    return {"stage": 4, "label": "Critical"}


def _get_recommendation(stage: int) -> str:
    """Get recommendation text for a condition stage."""
    for rule in SCORING_RULES["recommendation_rules"]:
        if rule["severity_level"] == stage:
            return rule["recommendation"]
    return "Monitor regularly"


def _to_native(obj):
    """Recursively convert numpy types to Python-native types for JSON serialization."""
    if isinstance(obj, dict):
        return {k: _to_native(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_to_native(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return float(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    return obj


# ── Private pipeline helpers ─────────────────────────────────────────────

async def _resolve_channels_and_freqs(
    db: AsyncSession,
    asset_id,
    bearing_config: dict,
) -> tuple[dict, dict, object, object, object]:
    """Compute fault frequencies and resolve VEL/ACC/ENV channel IDs.

    Returns (fault_freqs_hz, channels, vel_channel_id, acc_channel_id, env_channel_id).
    """
    rpm = float(bearing_config["rpm"])
    running_speed_hz = rpm / 60.0
    fault_freqs_hz = {
        "BPFO": float(bearing_config["bpfo"]) * running_speed_hz,
        "BPFI": float(bearing_config["bpfi"]) * running_speed_hz,
        "BSF": float(bearing_config["bsf"]) * running_speed_hz,
        "FTF": float(bearing_config["ftf"]) * running_speed_hz,
    }
    channels = await resolve_measurement_channels(db, asset_id)
    vel_channel_id = channels.get("VEL", asset_id)
    acc_channel_id = channels.get("ACC", asset_id)
    env_channel_id = channels.get("ENV", asset_id)
    return fault_freqs_hz, running_speed_hz, vel_channel_id, acc_channel_id, env_channel_id


async def _fetch_env_rms_pair(
    db: AsyncSession,
    env_channel_id,
    baseline_date,
    eval_date,
    fallback_baseline: float,
    fallback_eval: float,
) -> tuple[float, float]:
    """Fetch envelope Peak-to-Peak measurements for baseline and eval dates.

    Falls back to the supplied RMS values when no envelope measurement exists.
    Returns (baseline_env_rms, eval_env_rms).
    """
    baseline_env_rms = await get_overall_measurement_by_date(db, env_channel_id, baseline_date, "Peak to Peak")
    eval_env_rms = await get_overall_measurement_by_date(db, env_channel_id, eval_date, "Peak to Peak")
    if baseline_env_rms is None:
        baseline_env_rms = fallback_baseline
    if eval_env_rms is None:
        eval_env_rms = fallback_eval
    return baseline_env_rms, eval_env_rms


async def _fetch_acc_rms_pair(
    db: AsyncSession,
    acc_channel_id,
    baseline_date,
    eval_date,
    fallback_baseline: float,
    fallback_eval: float,
) -> tuple[float, float]:
    """Fetch acceleration Peak (with RMS fallback) measurements for baseline and eval dates.

    Falls back to the supplied RMS values when no acceleration measurement exists.
    Returns (baseline_acc_rms, eval_acc_rms).
    """
    baseline_acc_rms = await get_overall_measurement_by_date(db, acc_channel_id, baseline_date, "Peak")
    eval_acc_rms = await get_overall_measurement_by_date(db, acc_channel_id, eval_date, "Peak")
    if baseline_acc_rms is None:
        baseline_acc_rms = await get_overall_measurement_by_date(db, acc_channel_id, baseline_date, "RMS")
    if eval_acc_rms is None:
        eval_acc_rms = await get_overall_measurement_by_date(db, acc_channel_id, eval_date, "RMS")
    if baseline_acc_rms is None:
        baseline_acc_rms = fallback_baseline
    if eval_acc_rms is None:
        eval_acc_rms = fallback_eval
    return baseline_acc_rms, eval_acc_rms


async def _fetch_overall_measurements(
    db: AsyncSession,
    vel_channel_id,
    acc_channel_id,
    env_channel_id,
    date_from,
    date_to,
) -> dict:
    """Select baseline/eval dates and fetch overall RMS/Peak measurements.

    Returns dict with keys: baseline_eval, baseline_env_rms, eval_env_rms,
    baseline_acc_rms, eval_acc_rms, baseline_date, eval_date.
    """
    baseline_eval = await select_baseline_and_evaluation(db, vel_channel_id, date_from, date_to)
    baseline_date = baseline_eval["baseline_date"]
    eval_date = baseline_eval["eval_date"]

    if baseline_date is None or eval_date is None:
        raise ValueError("No measurement data found in the specified date range")

    baseline_env_rms, eval_env_rms = await _fetch_env_rms_pair(
        db, env_channel_id, baseline_date, eval_date,
        baseline_eval["baseline_rms"], baseline_eval["eval_rms"],
    )
    baseline_acc_rms, eval_acc_rms = await _fetch_acc_rms_pair(
        db, acc_channel_id, baseline_date, eval_date,
        baseline_eval["baseline_rms"], baseline_eval["eval_rms"],
    )

    return {
        "baseline_eval": baseline_eval,
        "baseline_date": baseline_date,
        "eval_date": eval_date,
        "baseline_env_rms": baseline_env_rms,
        "eval_env_rms": eval_env_rms,
        "baseline_acc_rms": baseline_acc_rms,
        "eval_acc_rms": eval_acc_rms,
    }


async def _fetch_waveforms_and_td_features(
    db: AsyncSession,
    acc_channel_id,
    env_channel_id,
    baseline_date,
    eval_date,
    baseline_acc_rms: float,
    eval_acc_rms: float,
) -> dict:
    """Fetch waveforms for both dates and compute time-domain features.

    Returns dict with keys: baseline_acc_wf, eval_acc_wf, baseline_env_wf,
    eval_env_wf, baseline_td, eval_td.
    """
    # Envelope waveforms
    baseline_env_wf = await get_waveform_by_date(db, env_channel_id, baseline_date, "envelope")
    if baseline_env_wf is None:
        baseline_env_wf = await get_waveform_by_date(db, env_channel_id, baseline_date, "envelope_acceleration")
    eval_env_wf = await get_waveform_by_date(db, env_channel_id, eval_date, "envelope")
    if eval_env_wf is None:
        eval_env_wf = await get_waveform_by_date(db, env_channel_id, eval_date, "envelope_acceleration")

    # Acceleration waveforms
    baseline_acc_wf = await get_waveform_by_date(db, acc_channel_id, baseline_date, "acceleration")
    eval_acc_wf = await get_waveform_by_date(db, acc_channel_id, eval_date, "acceleration")

    # Time-domain features (acceleration preferred, fallback to envelope)
    baseline_td_wf = baseline_acc_wf or baseline_env_wf
    eval_td_wf = eval_acc_wf or eval_env_wf

    baseline_td = {"rms": baseline_acc_rms or 0, "peak": 0, "crest_factor": 0, "kurtosis_value": 3.0}
    eval_td = {"rms": eval_acc_rms or 0, "peak": 0, "crest_factor": 0, "kurtosis_value": 3.0}
    if baseline_td_wf:
        baseline_td = compute_time_domain_features(baseline_td_wf["signal"])
    if eval_td_wf:
        eval_td = compute_time_domain_features(eval_td_wf["signal"])

    return {
        "baseline_acc_wf": baseline_acc_wf,
        "eval_acc_wf": eval_acc_wf,
        "baseline_env_wf": baseline_env_wf,
        "eval_env_wf": eval_env_wf,
        "baseline_td": baseline_td,
        "eval_td": eval_td,
    }


def _compute_fft_and_envelope_spectra(
    baseline_fft_wf,
    eval_fft_wf,
    fault_freqs_hz: dict,
    running_speed_hz: float,
) -> dict:
    """Compute FFT, harmonic/sideband analysis, and envelope spectra for both dates.

    Returns dict with keys: baseline_harmonics_data, eval_harmonics_data,
    baseline_sideband_data, eval_sideband_data, baseline_envelope_spectrum,
    eval_envelope_spectrum, baseline_detected_peaks, eval_detected_peaks.
    """
    baseline_harmonics_data: dict = {}
    eval_harmonics_data: dict = {}
    baseline_sideband_data: dict = {}
    eval_sideband_data: dict = {}
    baseline_envelope_spectrum: dict = {}
    eval_envelope_spectrum: dict = {}
    baseline_detected_peaks: dict = {}
    eval_detected_peaks: dict = {}

    if baseline_fft_wf:
        b_freqs, b_amps = compute_fft(baseline_fft_wf["signal"], baseline_fft_wf["sampling_rate"])
        baseline_harmonics_data = detect_fault_harmonics(b_freqs, b_amps, fault_freqs_hz)
        baseline_sideband_data = analyze_fault_sidebands(b_freqs, b_amps, fault_freqs_hz, running_speed_hz)
        b_freqs_np = np.array(b_freqs)
        b_amps_np = np.array(b_amps)
        b_mask = b_freqs_np <= 1000.0
        env_freqs_b = b_freqs_np[b_mask]
        env_spec_b = b_amps_np[b_mask]
        baseline_envelope_spectrum = {
            "frequencies": _sanitize_array(env_freqs_b),
            "spectrum": _sanitize_array(env_spec_b),
        }
        baseline_detected_peaks = detect_fault_harmonics_advanced(
            frequencies=env_freqs_b,
            spectrum=env_spec_b,
            fault_freqs=fault_freqs_hz,
            n_harmonics=5,
            tolerance_percent=0.02,
        )

    if eval_fft_wf:
        e_freqs, e_amps = compute_fft(eval_fft_wf["signal"], eval_fft_wf["sampling_rate"])
        eval_harmonics_data = detect_fault_harmonics(e_freqs, e_amps, fault_freqs_hz)
        eval_sideband_data = analyze_fault_sidebands(e_freqs, e_amps, fault_freqs_hz, running_speed_hz)
        e_freqs_np = np.array(e_freqs)
        e_amps_np = np.array(e_amps)
        e_mask = e_freqs_np <= 1000.0
        env_freqs_e = e_freqs_np[e_mask]
        env_spec_e = e_amps_np[e_mask]
        eval_envelope_spectrum = {
            "frequencies": _sanitize_array(env_freqs_e),
            "spectrum": _sanitize_array(env_spec_e),
        }
        eval_detected_peaks = detect_fault_harmonics_advanced(
            frequencies=env_freqs_e,
            spectrum=env_spec_e,
            fault_freqs=fault_freqs_hz,
            n_harmonics=5,
            tolerance_percent=0.02,
        )

    return {
        "baseline_harmonics_data": baseline_harmonics_data,
        "eval_harmonics_data": eval_harmonics_data,
        "baseline_sideband_data": baseline_sideband_data,
        "eval_sideband_data": eval_sideband_data,
        "baseline_envelope_spectrum": baseline_envelope_spectrum,
        "eval_envelope_spectrum": eval_envelope_spectrum,
        "baseline_detected_peaks": baseline_detected_peaks,
        "eval_detected_peaks": eval_detected_peaks,
    }


def _compute_kurtograms(baseline_fft_wf, eval_fft_wf, fault_freqs_hz: dict) -> dict:
    """Compute kurtograms and fault-frequency kurtosis analysis for both dates.

    Returns dict with keys: baseline_kurtogram, eval_kurtogram,
    baseline_kurtogram_full, eval_kurtogram_full.
    """
    baseline_kurtogram: dict = {}
    eval_kurtogram: dict = {}
    baseline_kurtogram_full: dict = {}
    eval_kurtogram_full: dict = {}

    if baseline_fft_wf:
        bk = compute_kurtogram_data(baseline_fft_wf["signal"], baseline_fft_wf["sampling_rate"])
        baseline_kurtogram = analyze_kurtosis_at_fault_freqs(
            bk["kurtosis_matrix"], bk["frequencies"], bk["bandwidth_labels"], fault_freqs_hz
        )
        baseline_kurtogram_full = {
            "frequencies": bk["frequencies"],
            "bandwidth_labels": bk["bandwidth_labels"],
            "kurtosis_matrix": bk["kurtosis_matrix"],
        }

    if eval_fft_wf:
        ek = compute_kurtogram_data(eval_fft_wf["signal"], eval_fft_wf["sampling_rate"])
        eval_kurtogram = analyze_kurtosis_at_fault_freqs(
            ek["kurtosis_matrix"], ek["frequencies"], ek["bandwidth_labels"], fault_freqs_hz
        )
        eval_kurtogram_full = {
            "frequencies": ek["frequencies"],
            "bandwidth_labels": ek["bandwidth_labels"],
            "kurtosis_matrix": ek["kurtosis_matrix"],
        }

    return {
        "baseline_kurtogram": baseline_kurtogram,
        "eval_kurtogram": eval_kurtogram,
        "baseline_kurtogram_full": baseline_kurtogram_full,
        "eval_kurtogram_full": eval_kurtogram_full,
    }


def _score_all_parameters(
    baseline_env_rms,
    eval_env_rms,
    baseline_acc_rms,
    eval_acc_rms,
    baseline_harmonics_data: dict,
    eval_harmonics_data: dict,
    baseline_sideband_data: dict,
    eval_sideband_data: dict,
    baseline_td: dict,
    eval_td: dict,
) -> list[dict]:
    """Score all parameters A–J and return the list of score dicts."""

    def _get_harmonic_energy(data: dict, fault: str) -> float:
        return data.get(fault, {}).get("total_energy", 0.0)

    def _get_sideband_energy(data: dict, fault: str) -> float:
        return data.get(fault, {}).get("total_energy", 0.0)

    # A: Overall envelope value
    var_a = _compute_variance_pct(max(baseline_env_rms or 0, 1e-6), eval_env_rms or 0)
    score_a = _score_parameter("A", var_a)
    score_a["baseline_value"] = baseline_env_rms
    score_a["eval_value"] = eval_env_rms

    # B: Overall acceleration value
    var_b = _compute_variance_pct(max(baseline_acc_rms or 0, 1e-6), eval_acc_rms or 0)
    score_b = _score_parameter("B", var_b)
    score_b["baseline_value"] = baseline_acc_rms
    score_b["eval_value"] = eval_acc_rms

    # C: BPFO harmonic energy
    b_bpfo = _get_harmonic_energy(baseline_harmonics_data, "BPFO")
    e_bpfo = _get_harmonic_energy(eval_harmonics_data, "BPFO")
    var_c = _compute_variance_pct(max(b_bpfo, 1e-6), e_bpfo)
    score_c = _score_parameter("C", var_c)
    score_c["baseline_value"] = b_bpfo
    score_c["eval_value"] = e_bpfo

    # D: BPFI harmonic energy
    b_bpfi = _get_harmonic_energy(baseline_harmonics_data, "BPFI")
    e_bpfi = _get_harmonic_energy(eval_harmonics_data, "BPFI")
    var_d = _compute_variance_pct(max(b_bpfi, 1e-6), e_bpfi)
    score_d = _score_parameter("D", var_d)
    score_d["baseline_value"] = b_bpfi
    score_d["eval_value"] = e_bpfi

    # E: BSF harmonic energy
    b_bsf = _get_harmonic_energy(baseline_harmonics_data, "BSF")
    e_bsf = _get_harmonic_energy(eval_harmonics_data, "BSF")
    var_e = _compute_variance_pct(max(b_bsf, 1e-6), e_bsf)
    score_e = _score_parameter("E", var_e)
    score_e["baseline_value"] = b_bsf
    score_e["eval_value"] = e_bsf

    # F: FTF harmonic energy
    b_ftf = _get_harmonic_energy(baseline_harmonics_data, "FTF")
    e_ftf = _get_harmonic_energy(eval_harmonics_data, "FTF")
    var_f = _compute_variance_pct(max(b_ftf, 1e-6), e_ftf)
    score_f = _score_parameter("F", var_f)
    score_f["baseline_value"] = b_ftf
    score_f["eval_value"] = e_ftf

    # G: Total harmonic energy (sum of C-F energies)
    b_total = b_bpfo + b_bpfi + b_bsf + b_ftf
    e_total = e_bpfo + e_bpfi + e_bsf + e_ftf
    var_g = _compute_variance_pct(max(b_total, 1e-6), e_total)
    score_g = _score_parameter("G", var_g)
    score_g["baseline_value"] = b_total
    score_g["eval_value"] = e_total

    # H: BPFI sideband energy
    b_bpfi_sb = _get_sideband_energy(baseline_sideband_data, "BPFI")
    e_bpfi_sb = _get_sideband_energy(eval_sideband_data, "BPFI")
    var_h = _compute_variance_pct(max(b_bpfi_sb, 1e-6), e_bpfi_sb)
    score_h = _score_parameter("H", var_h)
    score_h["baseline_value"] = b_bpfi_sb
    score_h["eval_value"] = e_bpfi_sb

    # I: Kurtosis
    var_i = _compute_variance_pct(max(baseline_td["kurtosis_value"], 1e-6), eval_td["kurtosis_value"])
    score_i = _score_parameter("I", var_i)
    score_i["baseline_value"] = baseline_td["kurtosis_value"]
    score_i["eval_value"] = eval_td["kurtosis_value"]

    # J: Crest factor
    var_j = _compute_variance_pct(max(baseline_td["crest_factor"], 1e-6), eval_td["crest_factor"])
    score_j = _score_parameter("J", var_j)
    score_j["baseline_value"] = baseline_td["crest_factor"]
    score_j["eval_value"] = eval_td["crest_factor"]

    return [score_a, score_b, score_c, score_d, score_e,
            score_f, score_g, score_h, score_i, score_j]


def _waveform_info(wf: dict | None) -> dict:
    """Extract waveform metadata for storage."""
    return {
        "has_data": wf is not None,
        "data_type": wf.get("data_type") if wf else None,
        "sampling_rate": wf.get("sampling_rate") if wf else None,
    }


def _build_fault_details(fault_type: str, mdata: dict) -> dict:
    """Build fault diagnosis detail dict for a single fault type."""
    is_bpfo = fault_type == "BPFO"
    return _to_native({
        "baseline_harmonics": mdata.get("baseline_harmonics_data", {}).get(fault_type, {}),
        "eval_harmonics": mdata.get("eval_harmonics_data", {}).get(fault_type, {}),
        "baseline_sidebands": mdata.get("baseline_sideband_data", {}).get(fault_type, {}),
        "eval_sidebands": mdata.get("eval_sideband_data", {}).get(fault_type, {}),
        "baseline_kurtogram": mdata.get("baseline_kurtogram", {}).get(fault_type, {}),
        "eval_kurtogram": mdata.get("eval_kurtogram", {}).get(fault_type, {}),
        "baseline_envelope_spectrum": mdata.get("baseline_envelope_spectrum", {}) if is_bpfo else {},
        "eval_envelope_spectrum": mdata.get("eval_envelope_spectrum", {}) if is_bpfo else {},
        "baseline_detected_peaks": mdata.get("baseline_detected_peaks", {}).get(fault_type, []) if is_bpfo else [],
        "eval_detected_peaks": mdata.get("eval_detected_peaks", {}).get(fault_type, []) if is_bpfo else [],
    })


def _persist_diagnosis_results(
    db: AsyncSession,
    session,
    all_scores: list[dict],
    total_score: float,
    condition: dict,
    recommendation: str,
    baseline_eval: dict,
    bearing_config: dict,
    fault_freqs_hz: dict,
    measurement_data: dict,
    insights: dict,
    drive_end_name: str,
) -> None:
    """Persist DerivedFeature, FaultDiagnosis, and BearingAssessment records.

    baseline_eval must contain baseline_date and eval_date keys.
    measurement_data keys: baseline_harmonics_data, eval_harmonics_data,
    baseline_sideband_data, eval_sideband_data, baseline_kurtogram, eval_kurtogram,
    baseline_envelope_spectrum, eval_envelope_spectrum, baseline_detected_peaks,
    eval_detected_peaks, baseline_kurtogram_full, eval_kurtogram_full,
    baseline_acc_wf, eval_acc_wf, baseline_td, eval_td.
    """
    baseline_date = baseline_eval["baseline_date"]
    eval_date = baseline_eval["eval_date"]
    baseline_td = measurement_data["baseline_td"]
    eval_td = measurement_data["eval_td"]
    baseline_acc_wf = measurement_data["baseline_acc_wf"]
    eval_acc_wf = measurement_data["eval_acc_wf"]

    # Store time-domain features
    for td_data, prefix in [(baseline_td, "baseline"), (eval_td, "evaluation")]:
        date_val = baseline_date if prefix == "baseline" else eval_date
        for feat_name, feat_val in td_data.items():
            db.add(DerivedFeature(
                analysis_session_id=session.id,
                feature_name=f"{prefix}_{feat_name}",
                feature_value=float(feat_val),
                unit="",
                metadata_={"date": str(date_val)},
            ))

    # Store fault diagnosis records (per fault type)
    for fault_type in ["BPFO", "BPFI", "BSF", "FTF"]:
        db.add(FaultDiagnosis(
            analysis_session_id=session.id,
            fault_code=fault_type,
            severity_level=condition["stage"],
            score=total_score,
            recommendation=recommendation,
            details=_build_fault_details(fault_type, measurement_data),
        ))

    baseline_detected_peaks = measurement_data.get("baseline_detected_peaks", {})
    eval_detected_peaks = measurement_data.get("eval_detected_peaks", {})

    # Store bearing assessment
    db.add(BearingAssessment(
        analysis_session_id=session.id,
        drive_end=drive_end_name,
        overall_score=total_score,
        condition_stage=condition["stage"],
        condition_label=condition["label"],
        parameters=_to_native({
            "scores": list(all_scores),
            "bearing_config": bearing_config,
            "baseline_date": str(baseline_date),
            "eval_date": str(eval_date),
            "baseline_rms": baseline_eval["baseline_rms"],
            "eval_rms": baseline_eval["eval_rms"],
            "fault_freqs_hz": {k: round(v, 2) for k, v in fault_freqs_hz.items()},
            "baseline_envelope_spectrum": measurement_data.get("baseline_envelope_spectrum", {}),
            "eval_envelope_spectrum": measurement_data.get("eval_envelope_spectrum", {}),
            "baseline_detected_peaks": dict(baseline_detected_peaks) if baseline_detected_peaks else {},
            "eval_detected_peaks": dict(eval_detected_peaks) if eval_detected_peaks else {},
            "baseline_kurtogram_full": measurement_data.get("baseline_kurtogram_full", {}),
            "eval_kurtogram_full": measurement_data.get("eval_kurtogram_full", {}),
            "baseline_waveform_info": _waveform_info(baseline_acc_wf),
            "eval_waveform_info": _waveform_info(eval_acc_wf),
            "insights": insights,
        }),
        recommendation=recommendation,
    ))


# ── Main pipeline ────────────────────────────────────────────────────────

async def run_bearing_diagnosis(
    db: AsyncSession,
    session: AnalysisSession,
    asset_id: UUID,
    date_from: date,
    date_to: date,
    bearing_config: dict,
) -> dict:
    """Run the full bearing fault diagnosis pipeline.

    Args:
        db: Database session.
        session: The AnalysisSession ORM object (already flushed).
        asset_id: The drive-end asset to analyze.
        date_from, date_to: Date range for analysis.
        bearing_config: Dict with keys: rpm, bpfo, bpfi, bsf, ftf (multipliers).

    Returns:
        Summary dict with assessment results.
    """
    logger.info(f"Starting bearing diagnosis for session={session.id}, asset={asset_id}")

    # 1. Compute fault frequencies and resolve measurement channels
    fault_freqs_hz, running_speed_hz, vel_channel_id, acc_channel_id, env_channel_id = (
        await _resolve_channels_and_freqs(db, asset_id, bearing_config)
    )
    logger.info(f"Fault frequencies (Hz): {fault_freqs_hz}, running speed: {running_speed_hz:.2f} Hz")

    # 2–3. Select baseline/eval dates and fetch overall measurements
    measurements = await _fetch_overall_measurements(
        db, vel_channel_id, acc_channel_id, env_channel_id, date_from, date_to
    )
    baseline_eval = measurements["baseline_eval"]
    baseline_date = measurements["baseline_date"]
    eval_date = measurements["eval_date"]
    baseline_env_rms = measurements["baseline_env_rms"]
    eval_env_rms = measurements["eval_env_rms"]
    baseline_acc_rms = measurements["baseline_acc_rms"]
    eval_acc_rms = measurements["eval_acc_rms"]
    logger.info(f"Baseline: {baseline_date} (RMS={baseline_eval['baseline_rms']:.4f}), "
                f"Eval: {eval_date} (RMS={baseline_eval['eval_rms']:.4f})")

    # 4–5. Fetch waveforms and compute time-domain features
    wf_data = await _fetch_waveforms_and_td_features(
        db, acc_channel_id, env_channel_id,
        baseline_date, eval_date,
        baseline_acc_rms, eval_acc_rms,
    )
    baseline_acc_wf = wf_data["baseline_acc_wf"]
    eval_acc_wf = wf_data["eval_acc_wf"]
    baseline_env_wf = wf_data["baseline_env_wf"]
    eval_env_wf = wf_data["eval_env_wf"]
    baseline_td = wf_data["baseline_td"]
    eval_td = wf_data["eval_td"]
    logger.info(f"Baseline TD: RMS={baseline_td['rms']:.4f}, Kurtosis={baseline_td['kurtosis_value']:.4f}")
    logger.info(f"Eval TD: RMS={eval_td['rms']:.4f}, Kurtosis={eval_td['kurtosis_value']:.4f}")

    # 6. Compute FFT, harmonics/sidebands, and envelope spectra
    baseline_fft_wf = baseline_env_wf or baseline_acc_wf
    eval_fft_wf = eval_env_wf or eval_acc_wf
    fft_data = _compute_fft_and_envelope_spectra(baseline_fft_wf, eval_fft_wf, fault_freqs_hz, running_speed_hz)
    baseline_harmonics_data = fft_data["baseline_harmonics_data"]
    eval_harmonics_data = fft_data["eval_harmonics_data"]
    baseline_sideband_data = fft_data["baseline_sideband_data"]
    eval_sideband_data = fft_data["eval_sideband_data"]
    baseline_envelope_spectrum = fft_data["baseline_envelope_spectrum"]
    eval_envelope_spectrum = fft_data["eval_envelope_spectrum"]
    baseline_detected_peaks = fft_data["baseline_detected_peaks"]
    eval_detected_peaks = fft_data["eval_detected_peaks"]
    if baseline_fft_wf:
        harm_summary = ", ".join(f"{k}={v['total_energy']:.4f}" for k, v in baseline_harmonics_data.items())
        logger.info(f"Baseline FFT from {baseline_fft_wf['data_type']}, harmonics: [{harm_summary}]")
    if eval_fft_wf:
        harm_summary = ", ".join(f"{k}={v['total_energy']:.4f}" for k, v in eval_harmonics_data.items())
        logger.info(f"Eval FFT from {eval_fft_wf['data_type']}, harmonics: [{harm_summary}]")

    # 7. Compute kurtograms
    kurt_data = _compute_kurtograms(baseline_fft_wf, eval_fft_wf, fault_freqs_hz)
    baseline_kurtogram = kurt_data["baseline_kurtogram"]
    eval_kurtogram = kurt_data["eval_kurtogram"]
    baseline_kurtogram_full = kurt_data["baseline_kurtogram_full"]
    eval_kurtogram_full = kurt_data["eval_kurtogram_full"]

    # 8–9. Score parameters A–J and compute total weighted score
    all_scores = _score_all_parameters(
        baseline_env_rms, eval_env_rms,
        baseline_acc_rms, eval_acc_rms,
        baseline_harmonics_data, eval_harmonics_data,
        baseline_sideband_data, eval_sideband_data,
        baseline_td, eval_td,
    )
    total_score = sum(s["score"] for s in all_scores)
    logger.info(f"Total score: {total_score}")

    # 10. Condition stage
    condition = _determine_condition(total_score)
    recommendation = _get_recommendation(condition["stage"])
    logger.info(f"Condition: Stage {condition['stage']} ({condition['label']})")

    # 11–12. Generate insights and persist all results
    logger.info("Generating report insights...")
    asset_row = (await db.execute(
        sa_select(Asset.name).where(Asset.id == asset_id)
    )).scalar_one_or_none()
    drive_end_name = asset_row or "Unknown"
    insights = generate_complete_insights(
        parameters=all_scores,
        overall_score=total_score,
        condition_stage=condition["stage"],
        condition_label=condition["label"],
        fault_freqs_hz=fault_freqs_hz,
        drive_end=drive_end_name,
    )
    logger.info("Insights generated successfully")

    _persist_diagnosis_results(
        db=db,
        session=session,
        all_scores=all_scores,
        total_score=total_score,
        condition=condition,
        recommendation=recommendation,
        baseline_eval=baseline_eval,
        bearing_config=bearing_config,
        fault_freqs_hz=fault_freqs_hz,
        measurement_data={
            "baseline_harmonics_data": baseline_harmonics_data,
            "eval_harmonics_data": eval_harmonics_data,
            "baseline_sideband_data": baseline_sideband_data,
            "eval_sideband_data": eval_sideband_data,
            "baseline_kurtogram": baseline_kurtogram,
            "eval_kurtogram": eval_kurtogram,
            "baseline_envelope_spectrum": baseline_envelope_spectrum,
            "eval_envelope_spectrum": eval_envelope_spectrum,
            "baseline_detected_peaks": baseline_detected_peaks,
            "eval_detected_peaks": eval_detected_peaks,
            "baseline_kurtogram_full": baseline_kurtogram_full,
            "eval_kurtogram_full": eval_kurtogram_full,
            "baseline_acc_wf": baseline_acc_wf,
            "eval_acc_wf": eval_acc_wf,
            "baseline_td": baseline_td,
            "eval_td": eval_td,
        },
        insights=insights,
        drive_end_name=drive_end_name,
    )

    # Mark session complete
    session.status = "complete"
    session.completed_at = datetime.now(timezone.utc)
    await db.flush()

    logger.info(f"Bearing diagnosis complete for session={session.id}")

    return {
        "total_score": total_score,
        "condition_stage": condition["stage"],
        "condition_label": condition["label"],
        "recommendation": recommendation,
        "parameters": all_scores,
        "baseline_date": str(baseline_date),
        "eval_date": str(eval_date),
    }
