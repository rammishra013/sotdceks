"""
Report insights service — Generate structured Observations, Analysis, and Recommendations
sections for bearing condition assessment reports.

This service generates deterministic, data-driven insights based on bearing assessment
scores and parameter variance. The output matches the reference system format used in
professional vibration analysis reports.
"""

from typing import Dict, List, Any
import logging

logger = logging.getLogger(__name__)


# ── 1. Observations Section ─────────────────────────────────────────────────


def _best_and_current(p: Dict[str, Any]):
    """Return (best_ref, current_val, pct_change) where best_ref = min(baseline, eval)."""
    b = p.get("baseline_value") or 0
    e = p.get("eval_value") or 0
    ref = min(b, e)
    cur = max(b, e)
    pct = ((cur - ref) / ref * 100) if ref else 0.0
    return ref, cur, pct


def _build_fault_observation(
    fault_params: Dict[str, str],
    get_param,
) -> str | None:
    """Scan fault parameters and return a bullet for the highest-increase fault.

    Returns None when no fault parameters are present.
    """
    fault_summary = []
    max_increase_fault = None
    max_increase_pct = 0.0

    for param_id, fault_name in fault_params.items():
        param = get_param(param_id)
        if param:
            ref, cur, pct = _best_and_current(param)
            fault_summary.append(f"{fault_name} +{pct:.2f}%")
            if pct > max_increase_pct:
                max_increase_pct = pct
                max_increase_fault = (fault_name, ref, cur, pct)

    if not max_increase_fault:
        return None

    fault_name, ref, cur, pct = max_increase_fault
    others = [s for s in fault_summary if not s.startswith(fault_name)]
    others_str = f" Others: {', '.join(others)}." if others else ""
    return (
        f"• Total harmonic energy has increased most for {fault_name} "
        f"from {ref:.4f} (best) to {cur:.4f} (current). "
        f"This rise is around {pct:.2f}%.{others_str}"
    )


def generate_observations(
    parameters: List[Dict[str, Any]],
    _drive_end: str = "Unknown",
) -> str:
    """Generate observations section listing measured parameters and their changes.

    This section includes:
    - Overall envelope value increase
    - Overall acceleration value increase
    - Individual fault harmonic energy increases (BPFO, BPFI, BSF, FTF)
    - Total harmonic energy increase
    - Sideband energy increase
    - Overall bearing condition score

    Args:
        parameters: List of parameter dicts with keys: id, name, baseline_value,
                   eval_value, variance_pct, score, severity_level
        drive_end: Machine end identifier (e.g., "MND", "MDE", "PND")

    Returns:
        Formatted markdown text with bullet points
    """
    observations = []

    def get_param(param_id: str) -> Dict[str, Any] | None:
        return next((p for p in parameters if p.get("id") == param_id), None)

    # Parameter A: Overall envelope value
    param_a = get_param("A")
    if param_a:
        ref, cur, pct = _best_and_current(param_a)
        observations.append(
            f"• Overall envelope value has increased "
            f"from {ref:.4f} g (best) to {cur:.4f} g (current). "
            f"This rise is around {pct:.2f}%."
        )

    # Parameter B: Overall acceleration value
    param_b = get_param("B")
    if param_b:
        ref, cur, pct = _best_and_current(param_b)
        observations.append(
            f"• Overall acceleration value has increased "
            f"from {ref:.4f} g (best) to {cur:.4f} g (current). "
            f"This rise is around {pct:.2f}%."
        )

    # Parameters C-F: Individual fault harmonic energies — highest-increase fault
    fault_params = {"C": "BPFO", "D": "BPFI", "E": "BSF", "F": "FTF"}
    fault_bullet = _build_fault_observation(fault_params, get_param)
    if fault_bullet:
        observations.append(fault_bullet)

    # Parameter H: Sideband energy around BPFI
    param_h = get_param("H")
    if param_h:
        ref, cur, pct = _best_and_current(param_h)
        observations.append(
            f"• Total sideband energy around BPFI has increased "
            f"from {ref:.4f} (best) to {cur:.4f} (current). "
            f"This rise is around {pct:.2f}%."
        )

    # Overall bearing condition score
    total_score = sum(p.get("score", 0) for p in parameters)
    observations.append(f"• Overall bearing condition score is {total_score:.1f}.")

    return "\n".join(observations)


# ── 2. Analysis Section ──────────────────────────────────────────────────────

_FAULT_MAPPING = {
    "C": ("BPFO", "outer race"),
    "D": ("BPFI", "inner race"),
    "E": ("BSF", "rolling elements"),
    "F": ("FTF", "cage"),
}


def _collect_elevated_fault_bullets(
    fault_mapping: Dict[str, tuple],
    fault_freqs_hz: Dict[str, float],
    get_param,
) -> List[str]:
    """Return analysis bullets for faults at stage 3 (High) or stage 4 (Critical)."""
    bullets = []
    for param_id, (fault_name, component) in fault_mapping.items():
        param = get_param(param_id)
        if not param:
            continue
        severity = param.get("severity_level", 0)
        variance = param.get("variance_pct", 0)
        if severity >= 3:
            freq = fault_freqs_hz.get(fault_name, 0)
            severity_desc = "significant" if severity == 3 else "critical"
            change_dir = "increase" if variance > 0 else "decrease"
            bullets.append(
                f"• {fault_name} ({freq:.1f} Hz) shows {severity_desc} energy {change_dir} "
                f"({abs(variance):.1f}%), indicating developing fault in {component}."
            )
    return bullets


def _build_sideband_bullet(param_h: Dict[str, Any] | None) -> str | None:
    """Return a sideband analysis bullet when severity is stage 2 or higher."""
    if not param_h:
        return None
    severity = param_h.get("severity_level", 0)
    variance = param_h.get("variance_pct", 0)
    if severity < 2:
        return None
    change_dir = "rise" if variance > 0 else "drop"
    return (
        f"• Total sideband energy {change_dir} ({abs(variance):.1f}%) indicates change in "
        f"modulation of running speed around the central frequency of BPFI. "
        f"This could be due to damage in the race ways."
    )


def _build_kurtosis_bullet(param_i: Dict[str, Any] | None) -> str | None:
    """Return a kurtosis interpretation bullet, or None when within normal range."""
    if not param_i:
        return None
    current = param_i.get("eval_value", 3.0)
    baseline = param_i.get("baseline_value", 3.0)
    if baseline > current * 1.3:
        return (
            f"• Kurtosis decreased from {baseline:.2f} to {current:.2f}, "
            f"indicating fault progression from periodic impacts (early stage) "
            f"to continuous noise (advanced degradation)."
        )
    if current > baseline * 1.5:
        return (
            f"• Kurtosis increased from {baseline:.2f} to {current:.2f}, "
            f"indicating emergence of periodic impacts characteristic of bearing defects."
        )
    return None


def _build_fallback_bullet(parameters: List[Dict[str, Any]]) -> str:
    """Return a general health statement when no significant fault findings exist."""
    total_score = sum(p.get("score", 0) for p in parameters)
    if total_score <= 10:
        return (
            "• Bearing parameters show normal operating condition with minor variations "
            "within acceptable limits."
        )
    return (
        "• Multiple bearing parameters show elevated energy levels indicating "
        "progressive bearing degradation requiring attention."
    )


def generate_analysis(
    parameters: List[Dict[str, Any]],
    fault_freqs_hz: Dict[str, float],
    _drive_end: str = "Unknown",
) -> str:
    """Generate analysis section interpreting fault mechanisms.

    This section provides diagnostic interpretation based on elevated parameters:
    - BPFO elevation → outer race damage
    - BPFI elevation → inner race damage
    - BSF elevation → rolling element (ball/roller) damage
    - FTF elevation → cage damage
    - Sideband energy → modulation indicating race damage progression

    Args:
        parameters: List of parameter dicts with score and severity data
        fault_freqs_hz: Dict of fault frequencies {"BPFO": 153.4, "BPFI": 243.9, ...}
        drive_end: Machine end identifier

    Returns:
        Formatted markdown text with bullet points
    """
    def get_param(param_id: str) -> Dict[str, Any] | None:
        return next((p for p in parameters if p.get("id") == param_id), None)

    analysis: List[str] = []

    # Elevated fault harmonics (parameters C, D, E, F)
    analysis.extend(
        _collect_elevated_fault_bullets(_FAULT_MAPPING, fault_freqs_hz, get_param)
    )

    # Sideband modulation (parameter H)
    sideband_bullet = _build_sideband_bullet(get_param("H"))
    if sideband_bullet:
        analysis.append(sideband_bullet)

    # Kurtosis interpretation (parameter I)
    kurtosis_bullet = _build_kurtosis_bullet(get_param("I"))
    if kurtosis_bullet:
        analysis.append(kurtosis_bullet)

    # Fallback when no significant findings
    if not analysis:
        analysis.append(_build_fallback_bullet(parameters))

    return "\n".join(analysis)


# ── 3. Recommendations Section ───────────────────────────────────────────────


def generate_recommendations(
    overall_score: float,
    condition_stage: int,
    _condition_label: str,
) -> str:
    """Generate recommendations section with maintenance actions.

    Recommendations are based on condition stage (1-4) derived from overall score:
    - Stage 1 (0-10): Normal - routine lubrication
    - Stage 2 (11-20): Acceptable - plan replacement in 4 weeks
    - Stage 3 (21-30): Poor - urgent replacement in 2 weeks + frequent monitoring
    - Stage 4 (31+): Critical - immediate replacement to prevent secondary damage

    Args:
        overall_score: Total weighted score (0-100)
        condition_stage: Numeric stage (1-4)
        condition_label: Stage label ("Good", "Fair", "Poor", "Critical")

    Returns:
        Formatted markdown text with bullet points
    """
    recommendations = []

    # Score and condition
    recommendations.append(f"• Overall bearing condition score is {overall_score:.1f}.")

    # Recommendation based on stage
    if condition_stage == 1:  # Stage 1: Good (0-10)
        recommendations.append("• Recommendation: Lubrication to be done.")
        recommendations.append("• Urgency: Low - Normal operating condition.")
        recommendations.append("• Timeline: Routine maintenance schedule.")
        recommendations.append("• Monitoring: Continue regular quarterly monitoring.")

    elif condition_stage == 2:  # Stage 2: Fair (11-20)
        recommendations.append(
            "• Recommendation: Lubrication to be done and bearing replacement "
            "to be planned in 4 weeks followed by frequent data collection."
        )
        recommendations.append("• Urgency: Moderate - Early stage degradation detected.")
        recommendations.append("• Timeline: Plan bearing replacement within 4 weeks.")
        recommendations.append("• Monitoring: Increase frequency to biweekly monitoring.")

    elif condition_stage == 3:  # Stage 3: Poor (21-30)
        recommendations.append(
            "• Recommendation: Lubrication to be done and bearing replacement "
            "to be planned in 2 weeks followed by frequent data collection "
            "and AI driven analysis."
        )
        recommendations.append("• Urgency: High - Significant deviation requiring urgent action.")
        recommendations.append("• Timeline: Plan bearing replacement within 2 weeks.")
        recommendations.append("• Monitoring: Frequent data collection with AI-driven analysis required.")

    else:  # Stage 4: Critical (31+)
        recommendations.append(
            "• Recommendation: Immediate bearing replacement as it may damage any time "
            "and lead to secondary damage to seals and shaft seizure."
        )
        recommendations.append("• Urgency: Critical - Immediate action required.")
        recommendations.append("• Timeline: Replace bearing immediately to prevent catastrophic failure.")
        recommendations.append(
            "• Monitoring: Continuous monitoring until replacement. "
            "Consider equipment shutdown if vibration continues to increase."
        )

    return "\n".join(recommendations)


# ── 4. Complete Insights Generator ───────────────────────────────────────────


def generate_complete_insights(
    parameters: List[Dict[str, Any]],
    overall_score: float,
    condition_stage: int,
    condition_label: str,
    fault_freqs_hz: Dict[str, float],
    drive_end: str = "Unknown",
) -> Dict[str, str]:
    """Generate all three insight sections for a bearing assessment report.

    Args:
        parameters: List of parameter dicts from BearingAssessment.parameters["scores"]
        overall_score: Total weighted score
        condition_stage: Numeric stage (1-4)
        condition_label: Stage label string
        fault_freqs_hz: Dict of fault frequencies in Hz
        drive_end: Machine end identifier

    Returns:
        Dict with keys: "observations", "analysis", "recommendations"
    """
    try:
        observations = generate_observations(parameters, drive_end)
        analysis = generate_analysis(parameters, fault_freqs_hz, drive_end)
        recommendations = generate_recommendations(overall_score, condition_stage, condition_label)

        return {
            "observations": observations,
            "analysis": analysis,
            "recommendations": recommendations,
        }
    except Exception as e:
        logger.error(f"Failed to generate insights: {e}")
        return {
            "observations": "• Analysis data unavailable.",
            "analysis": "• Unable to generate fault analysis.",
            "recommendations": "• Consult vibration analyst for manual review.",
        }
