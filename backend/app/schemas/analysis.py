"""
Pydantic v2 schemas for vibration analysis endpoints.
"""

from datetime import date, datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------

class AnalysisPreviewRequest(BaseModel):
    """Request a quick preview of baseline vs evaluation data."""

    asset_id: UUID
    drive_ends: list[str] = Field(..., min_length=1)
    date_from: date
    date_to: date


class TimeFftRequest(BaseModel):
    """Request time-domain and FFT data for a specific timestamp."""

    asset_id: UUID
    timestamp: datetime
    data_type: str = "velocity"


class BearingConfig(BaseModel):
    """Bearing frequency configuration (multipliers relative to RPM)."""

    rpm: float
    bpfo: float
    bpfi: float
    bsf: float
    ftf: float


class AnalysisRunRequest(BaseModel):
    """Request to execute a full analysis session."""

    asset_id: UUID
    drive_ends: list[str] = Field(..., min_length=1)
    date_from: date
    date_to: date
    analysis_type: str = "bearing"
    bearing_config: BearingConfig | None = None
    config: dict[str, Any] | None = None


class SpectrogramRequest(BaseModel):
    """Request a spectrogram computation."""

    asset_id: UUID
    timestamp: datetime
    data_type: str = "velocity"
    window_size: int | None = None
    overlap: float = 0.75


class WaterfallRequest(BaseModel):
    """Request 2D or 3D waterfall plot data."""

    asset_id: UUID
    date_from: date
    date_to: date
    data_type: str = "velocity"
    max_freq: float | None = None


class KurtogramRequest(BaseModel):
    """Request a kurtogram computation."""

    asset_id: UUID
    timestamp: datetime
    data_type: str = "velocity"


class CompareRequest(BaseModel):
    """Compare two analysis sessions."""

    session_id_a: UUID
    session_id_b: UUID


class FaultDiagnosisSummary(BaseModel):
    """Compact fault diagnosis for comparison."""

    fault_code: str
    severity_level: int
    score: float
    recommendation: str | None = None
    baseline_total_harmonic_energy: float = 0
    eval_total_harmonic_energy: float = 0
    baseline_total_sideband_energy: float = 0
    eval_total_sideband_energy: float = 0


class CompareSessionSummary(BaseModel):
    """One side of a session comparison."""

    id: UUID
    asset_id: UUID
    analysis_type: str | None = None
    status: str | None = None
    created_at: datetime | None = None
    drive_end: str | None = None
    overall_score: float = 0
    condition_stage: int = 0
    condition_label: str = ""
    recommendation: str | None = None
    baseline_date: str | None = None
    eval_date: str | None = None
    baseline_rms: float | None = None
    eval_rms: float | None = None
    parameters: list["ParameterScore"] = []
    fault_diagnoses: list[FaultDiagnosisSummary] = []

    model_config = ConfigDict(from_attributes=True)


class CompareResponse(BaseModel):
    """Side-by-side comparison of two sessions."""

    session_a: CompareSessionSummary
    session_b: CompareSessionSummary


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------

class DailyRmsPoint(BaseModel):
    date: date
    rms: float


class AnalysisPreviewResponse(BaseModel):
    """Preview data for a baseline / evaluation comparison."""

    baseline_date: date | None = None
    baseline_rms: float | None = None
    eval_date: date | None = None
    eval_rms: float | None = None
    all_dates: list[DailyRmsPoint] = []
    total_measurements: int = 0

    model_config = ConfigDict(from_attributes=True)


class TimeFftResponse(BaseModel):
    """Time-domain waveform and corresponding FFT output."""

    time_data: list[float] = []
    fft_frequencies: list[float] = []
    fft_amplitudes: list[float] = []
    sampling_rate: float = 0
    unit: str = ""
    data_type: str = ""

    model_config = ConfigDict(from_attributes=True)


class SpectrogramResponse(BaseModel):
    """Spectrogram computation result."""

    frequencies: list[float] = []
    times: list[float] = []
    power_matrix: list[list[float]] = []
    sampling_rate: float = 0
    unit: str = ""

    model_config = ConfigDict(from_attributes=True)


class WaterfallResponse(BaseModel):
    """Waterfall (stacked FFT) computation result."""

    frequencies: list[float] = []
    timestamps: list[str] = []
    amplitudes_matrix: list[list[float]] = []
    unit: str = ""

    model_config = ConfigDict(from_attributes=True)


class KurtogramResponse(BaseModel):
    """Kurtogram computation result."""

    frequencies: list[float] = []
    bandwidth_labels: list[str] = []
    kurtosis_matrix: list[list[float]] = []
    sampling_rate: float = 0

    model_config = ConfigDict(from_attributes=True)


class AnalysisSessionResponse(BaseModel):
    """Public representation of an analysis session."""

    id: UUID
    asset_id: UUID
    analysis_type: str | None = None
    status: str | None = None
    algorithm_version: str | None = None
    config: dict[str, Any] | None = None
    created_at: datetime | None = None
    completed_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class AnalysisStatusResponse(BaseModel):
    """Lightweight status check for a running analysis."""

    id: UUID
    status: str
    progress: float | None = None


# ---------------------------------------------------------------------------
# Bearing diagnosis response schemas
# ---------------------------------------------------------------------------

class ParameterScore(BaseModel):
    """One of the 10 (A–J) scored parameters."""

    id: str
    name: str = ""
    weightage: float = 0
    baseline_value: float | None = None
    eval_value: float | None = None
    variance_pct: float = 0
    severity_level: int = 0
    score: float = 0
    code: str = ""


class BearingAssessmentResponse(BaseModel):
    """Full bearing assessment result for a session."""

    id: UUID
    drive_end: str | None = None
    overall_score: float
    condition_stage: int
    condition_label: str
    recommendation: str | None = None
    parameters: list[ParameterScore] = []
    bearing_config: dict[str, Any] | None = None
    baseline_date: str | None = None
    eval_date: str | None = None
    baseline_rms: float | None = None
    eval_rms: float | None = None
    fault_freqs_hz: dict[str, float] | None = None
    # NEW: Structured insights for enhanced reports
    insights: dict[str, str] | None = None  # {observations, analysis, recommendations}
    # NEW: Envelope spectrum data for plotting
    baseline_envelope_spectrum: dict[str, list[float]] | None = None  # {frequencies, spectrum}
    eval_envelope_spectrum: dict[str, list[float]] | None = None
    baseline_detected_peaks: dict[str, list[dict]] | None = None  # per fault type
    eval_detected_peaks: dict[str, list[dict]] | None = None
    # NEW: Waveform metadata for fault comparison plots
    baseline_waveform_info: dict[str, Any] | None = None
    eval_waveform_info: dict[str, Any] | None = None
    # NEW: Full kurtogram data for heatmap visualization
    baseline_kurtogram_full: dict[str, list] | None = None  # {frequencies, bandwidth_labels, kurtosis_matrix}
    eval_kurtogram_full: dict[str, list] | None = None

    model_config = ConfigDict(from_attributes=True)


class WaveformComparisonResponse(BaseModel):
    """Waveform data for time-domain comparison plot."""

    baseline_waveform: list[float] | None = None
    eval_waveform: list[float] | None = None
    sampling_rate: float | None = None
    baseline_date: str | None = None
    eval_date: str | None = None
    data_type: str | None = None
    unit: str | None = None


class HarmonicDetail(BaseModel):
    """Single harmonic measurement (baseline vs eval)."""

    harmonic: int
    expected_freq: float
    baseline_actual_freq: float | None = None
    eval_actual_freq: float | None = None
    baseline_amplitude: float = 0
    eval_amplitude: float = 0


class SidebandDetail(BaseModel):
    """Single sideband measurement (baseline vs eval)."""

    harmonic: int
    central_freq: float
    baseline_avg_amp: float = 0
    eval_avg_amp: float = 0


class FaultDiagnosisResponse(BaseModel):
    """Per-fault-type diagnosis result."""

    id: UUID
    fault_code: str
    severity_level: int
    score: float
    recommendation: str | None = None
    harmonics: list[HarmonicDetail] = []
    sidebands: list[SidebandDetail] = []
    baseline_total_harmonic_energy: float = 0
    eval_total_harmonic_energy: float = 0
    baseline_total_sideband_energy: float = 0
    eval_total_sideband_energy: float = 0
    baseline_kurtogram: dict[str, Any] | None = None
    eval_kurtogram: dict[str, Any] | None = None

    model_config = ConfigDict(from_attributes=True)


class ComparisonDataResponse(BaseModel):
    """Structured data for frontend comparison charts."""

    fault_types: list[str] = []
    harmonics_comparison: dict[str, list[HarmonicDetail]] = {}
    sidebands_comparison: dict[str, list[SidebandDetail]] = {}
    kurtogram_comparison: dict[str, dict[str, Any]] = {}
    baseline_date: str | None = None
    eval_date: str | None = None
