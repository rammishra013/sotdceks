"""
Analysis service — signal processing computations ported from reference/calculation.py.

Functions:
- compute_fft: Time-domain → FFT (absolute magnitude)
- compute_spectrogram: Time-domain → spectrogram heatmap
- compute_kurtogram: Time-domain → kurtogram for bearing fault detection
- compute_waterfall: Multiple waveforms → stacked FFT (waterfall plot)
- compute_time_domain_features: RMS, Peak, Crest Factor, Kurtosis
- detect_fault_harmonics: Find peaks at bearing fault frequency harmonics
- analyze_fault_sidebands: Measure sideband amplitudes around fault harmonics
- analyze_kurtosis_at_fault_freqs: Extract kurtosis at specific fault frequencies
"""

import logging
from datetime import datetime, date, timezone
from uuid import UUID

import numpy as np
from scipy.signal import spectrogram as scipy_spectrogram, butter, lfilter, hilbert
from scipy.stats import kurtosis
from sqlalchemy import select, cast, Date
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.data import (
    TimeWaveformMetadata,
    TimeWaveformData,
    OverallMeasurement,
    SpectraMeasurement,
)
from app.models.analysis import AnalysisSession, DerivedFeature

logger = logging.getLogger(__name__)


# ── FFT computation ──────────────────────────────────────────────────────

def compute_fft(signal: list[float], sampling_rate: float) -> tuple[list[float], list[float]]:
    """Compute FFT (absolute magnitude) for a single time-domain signal.

    Returns (frequencies_hz, magnitudes).
    """
    arr = np.array(signal, dtype=np.float64)
    arr = arr[~np.isnan(arr)]
    if arr.size == 0:
        return [0.0], [0.0]

    n = len(arr)
    window = np.hanning(n)
    windowed = arr * window

    freqs = np.fft.rfftfreq(n, d=1.0 / sampling_rate)
    fft_vals = np.fft.rfft(windowed)
    magnitude = np.abs(fft_vals)

    return freqs.tolist(), magnitude.tolist()


def compute_fft_db(signal: list[float], sampling_rate: float) -> tuple[list[float], list[float]]:
    """Compute FFT in dB scale for a single time-domain signal.

    Returns (frequencies_hz, power_db).
    """
    arr = np.array(signal, dtype=np.float64)
    arr = arr[~np.isnan(arr)]
    if arr.size == 0:
        return [0.0], [0.0]

    n = len(arr)
    freqs = np.fft.rfftfreq(n, d=1.0 / sampling_rate)
    fft_vals = np.fft.rfft(arr * np.hanning(n))
    power_db = 10 * np.log10(np.abs(fft_vals) ** 2 + 1e-12)

    return freqs.tolist(), power_db.tolist()


# ── Spectrogram computation ─────────────────────────────────────────────

def compute_spectrogram_data(
    signal: list[float],
    sampling_rate: float,
    nperseg: int | None = None,
    noverlap_frac: float = 0.75,
) -> dict:
    """Compute spectrogram for a single time-domain signal.

    Returns {frequencies, times, power_matrix} where power_matrix is 2D
    (frequency x time).
    """
    arr = np.array(signal, dtype=np.float64)
    arr = arr[~np.isnan(arr)]
    if arr.size == 0:
        return {"frequencies": [], "times": [], "power_matrix": []}

    sig_len = len(arr)
    if nperseg is None:
        nperseg = min(1024, max(256, sig_len // 4))
    else:
        nperseg = min(nperseg, sig_len)

    noverlap = int(nperseg * noverlap_frac)
    noverlap = min(noverlap, nperseg - 1)

    f, t, sxx = scipy_spectrogram(
        arr,
        fs=sampling_rate,
        nperseg=nperseg,
        noverlap=noverlap,
        window="hann",
        scaling="density",
    )

    # Convert to dB scale for better visualization
    sxx_db = 10 * np.log10(sxx + 1e-12)

    return {
        "frequencies": f.tolist(),
        "times": t.tolist(),
        "power_matrix": sxx_db.tolist(),
    }


# ── Kurtogram computation ───────────────────────────────────────────────

def _normalize_band_cutoffs(
    lowcut: float,
    highcut: float,
    nyq: float,
    sub_band: int,
) -> tuple[float | None, float | None]:
    """Normalize band cutoff frequencies to [0, 1] range for Butterworth filter.

    Returns (low_norm, high_norm) or (None, None) when the band is out of range.
    """
    if highcut >= nyq:
        return None, None

    low_norm = lowcut / nyq
    high_norm = highcut / nyq

    if low_norm <= 0:
        if sub_band == 0:
            low_norm = 1e-9
        else:
            return None, None

    if high_norm >= 1:
        high_norm = 1 - 1e-9

    if low_norm > 0 and high_norm < 1:
        return low_norm, high_norm

    return None, None


def _apply_bandpass_kurtosis(
    arr: np.ndarray,
    low_norm: float,
    high_norm: float,
) -> float | None:
    """Apply bandpass filter and compute kurtosis of the envelope.

    Returns kurtosis value or None on failure.
    """
    try:
        b, a = butter(4, [low_norm, high_norm], btype="band", analog=False)
        filtered_signal = lfilter(b, a, arr)
        envelope = np.abs(hilbert(filtered_signal))
        return float(kurtosis(envelope, fisher=False))
    except Exception:
        return None


def _compute_band_kurtosis(
    arr: np.ndarray,
    nyq: float,
    band_width: float,
    sub_band: int,
) -> float | None:
    """Compute kurtosis for a single frequency band.

    Returns the kurtosis value or None if the band is invalid/out of range.
    """
    lowcut = sub_band * band_width
    highcut = (sub_band + 1) * band_width

    low_norm, high_norm = _normalize_band_cutoffs(lowcut, highcut, nyq, sub_band)
    if low_norm is None:
        return None

    return _apply_bandpass_kurtosis(arr, low_norm, high_norm)


def compute_kurtogram_data(
    signal: list[float],
    sampling_rate: float,
    max_level: int = 6,
) -> dict:
    """Compute kurtogram for bearing fault detection.

    Returns {frequencies, bandwidth_labels, kurtosis_matrix}.
    """
    arr = np.array(signal, dtype=np.float64)
    arr = arr[~np.isnan(arr)]
    if arr.size == 0:
        return {"frequencies": [], "bandwidth_labels": [], "kurtosis_matrix": []}

    nyq = 0.5 * sampling_rate
    kurtosis_matrix = np.zeros((max_level, 2 ** max_level))
    bandwidth_labels = []

    for level in range(max_level):
        num_bands = 2 ** (level + 1)
        band_width = sampling_rate / num_bands
        bandwidth_labels.append(f"{band_width:.2f} Hz")

        for sub_band in range(num_bands):
            k_val = _compute_band_kurtosis(arr, nyq, band_width, sub_band)
            if k_val is not None:
                kurtosis_matrix[level, sub_band] = k_val

    f_kurt = np.linspace(0, sampling_rate / 2, kurtosis_matrix.shape[1])

    return {
        "frequencies": f_kurt.tolist(),
        "bandwidth_labels": bandwidth_labels,
        "kurtosis_matrix": kurtosis_matrix.tolist(),
    }


# ── Waterfall (stacked FFT) computation ─────────────────────────────────

def _compute_fft_for_signal(
    signal: list[float],
    fs: float,
) -> tuple[np.ndarray | None, np.ndarray | None]:
    """Compute windowed FFT magnitude and frequency bins for a single signal.

    Returns (fft_freqs, magnitude) or (None, None) if the signal is empty.
    """
    arr = np.array(signal, dtype=np.float64)
    arr = arr[~np.isnan(arr)]
    if arr.size == 0:
        return None, None
    n = len(arr)
    windowed = arr * np.hanning(n)
    fft_vals = np.fft.rfft(windowed)
    fft_freqs = np.fft.rfftfreq(n, d=1.0 / fs)
    magnitude = np.abs(fft_vals)
    return fft_freqs, magnitude


def _apply_freq_cutoff(
    freqs: np.ndarray,
    amps_matrix: np.ndarray,
    max_freq: float | None,
) -> tuple[list, list]:
    """Slice frequency and amplitude arrays up to max_freq.

    Returns (freq_list, matrix_list) as plain Python lists.
    """
    freq_list = freqs.tolist()
    matrix_list = amps_matrix.tolist()
    if max_freq is not None and max_freq > 0:
        cutoff_idx = np.searchsorted(freqs, max_freq)
        freq_list = freqs[:cutoff_idx].tolist()
        matrix_list = amps_matrix[:, :cutoff_idx].tolist()
    return freq_list, matrix_list


def compute_waterfall_data(
    signals: list[list[float]],
    sampling_rates: list[float],
    timestamps: list[str],
    max_freq: float | None = None,
) -> dict:
    """Compute stacked FFT for 2D/3D waterfall plots.

    Returns {frequencies, timestamps, amplitudes_matrix} where each row
    is the FFT of one waveform.
    """
    if not signals:
        return {"frequencies": [], "timestamps": [], "amplitudes_matrix": []}

    amps_list = []
    freqs = None

    for i, signal in enumerate(signals):
        fft_freqs, magnitude = _compute_fft_for_signal(signal, sampling_rates[i])
        if magnitude is None:
            amps_list.append(None)
            continue
        if freqs is None:
            freqs = fft_freqs
        amps_list.append(magnitude)

    valid_amps = [a for a in amps_list if a is not None]
    if not valid_amps:
        return {"frequencies": [], "timestamps": [], "amplitudes_matrix": []}

    max_len = max(a.size for a in valid_amps)
    amps_matrix = np.zeros((len(amps_list), max_len))
    for i, a in enumerate(amps_list):
        if a is not None:
            amps_matrix[i, : a.size] = a

    if freqs is None or freqs.size != max_len:
        first_fs = sampling_rates[0] if sampling_rates else 1.0
        freqs = np.linspace(0, first_fs / 2, max_len)

    freq_list, matrix_list = _apply_freq_cutoff(freqs, amps_matrix, max_freq)

    return {
        "frequencies": freq_list,
        "timestamps": timestamps,
        "amplitudes_matrix": matrix_list,
    }


# ── Time-domain features ─────────────────────────────────────────────────

def compute_time_domain_features(signal: list[float]) -> dict:
    """Compute time-domain statistical features for a signal.

    Returns {rms, peak, crest_factor, kurtosis_value}.
    """
    arr = np.array(signal, dtype=np.float64)
    arr = arr[~np.isnan(arr)]
    if arr.size == 0:
        return {"rms": 0.0, "peak": 0.0, "crest_factor": 0.0, "kurtosis_value": 0.0}

    rms = float(np.sqrt(np.mean(arr ** 2)))
    peak = float(np.max(np.abs(arr)))
    crest_factor = peak / rms if rms > 0 else 0.0
    kurt = float(kurtosis(arr, fisher=False))

    return {
        "rms": rms,
        "peak": peak,
        "crest_factor": crest_factor,
        "kurtosis_value": kurt,
    }


# ── Fault frequency analysis ────────────────────────────────────────────

def _find_harmonic_peak(
    freqs: np.ndarray,
    amps: np.ndarray,
    target: float,
    tol: float,
    h: int,
) -> tuple[dict, float]:
    """Find the best-amplitude harmonic at a target frequency within tolerance.

    Returns (harmonic_dict, energy_contribution) where energy_contribution is 0
    when no bin falls within the tolerance band.
    """
    mask = (freqs >= target - tol) & (freqs <= target + tol)

    if not np.any(mask):
        return {
            "harmonic": h,
            "expected_freq": round(target, 2),
            "actual_freq": None,
            "amplitude": 0.0,
        }, 0.0

    band_f = freqs[mask]
    band_a = amps[mask]
    peak_idx = int(np.argmax(band_a))
    actual_f = float(band_f[peak_idx])
    peak_amp = float(band_a[peak_idx])

    # Also check the nominal bin amplitude
    nominal_idx = int(np.abs(freqs - target).argmin())
    nominal_amp = float(amps[nominal_idx])
    best_amp = max(peak_amp, nominal_amp)

    return {
        "harmonic": h,
        "expected_freq": round(target, 2),
        "actual_freq": round(actual_f, 2),
        "amplitude": round(best_amp, 6),
    }, best_amp


def _collect_fault_harmonics(
    freqs: np.ndarray,
    amps: np.ndarray,
    base_freq: float,
    freq_res: float,
    n_harmonics: int,
    tol_percent: float,
) -> tuple[list[dict], float]:
    """Build the harmonics list and total_energy for a single fault frequency.

    Returns (harmonics, total_energy).
    """
    harmonics: list[dict] = []
    total_energy = 0.0
    for h in range(1, n_harmonics + 1):
        target = base_freq * h
        tol = max(tol_percent * target, freq_res)
        entry, energy = _find_harmonic_peak(freqs, amps, target, tol, h)
        harmonics.append(entry)
        total_energy += energy
    return harmonics, total_energy


def detect_fault_harmonics(
    fft_freqs: list[float],
    fft_amps: list[float],
    fault_freqs_hz: dict[str, float],
    n_harmonics: int = 5,
    tol_percent: float = 0.02,
) -> dict:
    """Detect peaks at bearing fault frequency harmonics.

    Args:
        fft_freqs: FFT frequency bins (Hz).
        fft_amps: FFT magnitude values.
        fault_freqs_hz: Dict like {"BPFO": 153.4, "BPFI": 243.9, ...} (absolute Hz).
        n_harmonics: Number of harmonics to check (1x through Nx).
        tol_percent: Frequency tolerance as fraction of target freq.

    Returns dict keyed by fault type, each containing:
        harmonics: list of {harmonic, expected_freq, actual_freq, amplitude}
        total_energy: sum of all harmonic amplitudes
    """
    freqs = np.asarray(fft_freqs, dtype=np.float64)
    amps = np.asarray(fft_amps, dtype=np.float64)
    if freqs.size < 2:
        return {}

    freq_res = freqs[1] - freqs[0]
    results = {}

    for fault_name, base_freq in fault_freqs_hz.items():
        if base_freq is None or base_freq <= 0:
            continue
        harmonics, total_energy = _collect_fault_harmonics(
            freqs, amps, base_freq, freq_res, n_harmonics, tol_percent
        )
        results[fault_name] = {
            "harmonics": harmonics,
            "total_energy": round(total_energy, 6),
        }

    return results


def _pick_nearest_amp(
    freqs: np.ndarray,
    amps: np.ndarray,
    f_target: float,
) -> tuple[float | None, float | None]:
    """Return the (frequency, amplitude) of the nearest FFT bin to f_target.

    Returns (None, None) when f_target is outside the frequency range.
    """
    if f_target < freqs[0] or f_target > freqs[-1]:
        return None, None
    idx = int(np.abs(freqs - f_target).argmin())
    return float(freqs[idx]), float(amps[idx])


def _collect_sideband_harmonics(
    freqs: np.ndarray,
    amps: np.ndarray,
    base_freq: float,
    running_speed_hz: float,
    n_harmonics: int,
) -> tuple[list[dict], float]:
    """Build the sidebands list and total_energy for one fault type.

    Returns (sidebands, total_energy).
    """
    sidebands = []
    total_energy = 0.0

    for h in range(1, n_harmonics + 1):
        central = base_freq * h
        left_f = central - running_speed_hz
        right_f = central + running_speed_hz

        lf, la = _pick_nearest_amp(freqs, amps, left_f)
        rf, ra = _pick_nearest_amp(freqs, amps, right_f)

        valid = [x for x in [la, ra] if x is not None]
        avg = float(np.mean(valid)) if valid else 0.0
        total_energy += avg

        sidebands.append({
            "harmonic": h,
            "central_freq": round(central, 2),
            "left_freq": round(lf, 2) if lf is not None else None,
            "right_freq": round(rf, 2) if rf is not None else None,
            "left_amp": round(la, 6) if la is not None else None,
            "right_amp": round(ra, 6) if ra is not None else None,
            "avg_amp": round(avg, 6),
        })

    return sidebands, total_energy


def analyze_fault_sidebands(
    fft_freqs: list[float],
    fft_amps: list[float],
    fault_freqs_hz: dict[str, float],
    running_speed_hz: float,
    n_harmonics: int = 3,
) -> dict:
    """Measure sideband amplitudes (running speed ±) around fault harmonics.

    For each fault type, checks the first n_harmonics harmonics and measures
    amplitude at central_freq ± running_speed_hz.

    Returns dict keyed by fault type, each containing:
        sidebands: list of {harmonic, central_freq, left_freq, right_freq,
                            left_amp, right_amp, avg_amp}
        total_energy: sum of average amplitudes
    """
    freqs = np.asarray(fft_freqs, dtype=np.float64)
    amps = np.asarray(fft_amps, dtype=np.float64)
    if freqs.size < 2:
        return {}

    results = {}

    for fault_name, base_freq in fault_freqs_hz.items():
        if base_freq is None or base_freq <= 0:
            continue

        sidebands, total_energy = _collect_sideband_harmonics(
            freqs, amps, base_freq, running_speed_hz, n_harmonics
        )

        results[fault_name] = {
            "sidebands": sidebands,
            "total_energy": round(total_energy, 6),
        }

    return results


def analyze_kurtosis_at_fault_freqs(
    kurtosis_matrix: list[list[float]],
    frequencies: list[float],
    bandwidth_labels: list[str],
    fault_freqs_hz: dict[str, float],
) -> dict:
    """Extract kurtosis values at specific fault frequencies from kurtogram.

    Returns dict keyed by fault type, each containing:
        target_freq, closest_freq, max_kurtosis, optimal_level,
        optimal_bandwidth, kurtosis_values (per level)
    """
    k_matrix = np.asarray(kurtosis_matrix, dtype=np.float64)
    f_kurt = np.asarray(frequencies, dtype=np.float64)

    if k_matrix.size == 0 or f_kurt.size == 0:
        return {}

    results = {}
    for fault_name, freq_hz in fault_freqs_hz.items():
        if freq_hz is None or freq_hz <= 0:
            continue

        freq_idx = int(np.argmin(np.abs(f_kurt - freq_hz)))
        closest_freq = float(f_kurt[freq_idx])

        kurtosis_at_freq = k_matrix[:, freq_idx]
        max_level_idx = int(np.argmax(kurtosis_at_freq))
        max_kurtosis = float(kurtosis_at_freq[max_level_idx])

        results[fault_name] = {
            "target_freq": freq_hz,
            "closest_freq": round(closest_freq, 2),
            "max_kurtosis": round(max_kurtosis, 4),
            "optimal_level": max_level_idx,
            "optimal_bandwidth": bandwidth_labels[max_level_idx] if max_level_idx < len(bandwidth_labels) else "",
            "kurtosis_values": [round(float(v), 4) for v in kurtosis_at_freq],
        }

    return results


# ── DB helpers ───────────────────────────────────────────────────────────

async def get_waveform(
    db: AsyncSession,
    asset_id: UUID,
    timestamp: datetime,
    data_type: str = "velocity",
) -> dict | None:
    """Fetch a single waveform + metadata from the DB.

    Returns {signal, sampling_rate, samples, max_time, unit, data_type, timestamp}.
    """
    result = await db.execute(
        select(TimeWaveformMetadata)
        .options(selectinload(TimeWaveformMetadata.waveform_data))
        .where(
            TimeWaveformMetadata.asset_id == asset_id,
            TimeWaveformMetadata.timestamp == timestamp,
            TimeWaveformMetadata.data_type == data_type,
        )
        .limit(1)
    )
    meta = result.scalar_one_or_none()
    if meta is None or meta.waveform_data is None:
        return None

    return {
        "signal": meta.waveform_data.signal,
        "sampling_rate": meta.sampling_rate_hz,
        "samples": meta.samples,
        "max_time": meta.max_time,
        "unit": meta.unit,
        "data_type": meta.data_type,
        "timestamp": meta.timestamp.isoformat() if meta.timestamp else None,
    }


async def get_waveforms_in_range(
    db: AsyncSession,
    asset_id: UUID,
    date_from: date,
    date_to: date,
    data_type: str = "velocity",
) -> list[dict]:
    """Fetch all waveforms for an asset in a date range (for waterfall).

    Returns list of {signal, sampling_rate, timestamp, ...} ordered by timestamp.
    """
    result = await db.execute(
        select(TimeWaveformMetadata)
        .options(selectinload(TimeWaveformMetadata.waveform_data))
        .where(
            TimeWaveformMetadata.asset_id == asset_id,
            TimeWaveformMetadata.data_type == data_type,
            cast(TimeWaveformMetadata.timestamp, Date) >= date_from,
            cast(TimeWaveformMetadata.timestamp, Date) <= date_to,
        )
        .order_by(TimeWaveformMetadata.timestamp)
    )
    rows = result.scalars().all()

    waveforms = []
    for meta in rows:
        if meta.waveform_data is None:
            continue
        waveforms.append({
            "signal": meta.waveform_data.signal,
            "sampling_rate": meta.sampling_rate_hz,
            "samples": meta.samples,
            "max_time": meta.max_time,
            "unit": meta.unit,
            "data_type": meta.data_type,
            "timestamp": meta.timestamp.isoformat() if meta.timestamp else None,
        })
    return waveforms


async def get_waveform_by_date(
    db: AsyncSession,
    asset_id: UUID,
    target_date: date,
    data_type: str = "velocity",
) -> dict | None:
    """Fetch a waveform closest to a target date (for baseline/eval lookup).

    Finds any waveform on the given date for the specified data type.
    """
    result = await db.execute(
        select(TimeWaveformMetadata)
        .options(selectinload(TimeWaveformMetadata.waveform_data))
        .where(
            TimeWaveformMetadata.asset_id == asset_id,
            TimeWaveformMetadata.data_type == data_type,
            cast(TimeWaveformMetadata.timestamp, Date) == target_date,
        )
        .order_by(TimeWaveformMetadata.timestamp)
        .limit(1)
    )
    meta = result.scalar_one_or_none()
    if meta is None or meta.waveform_data is None:
        return None

    return {
        "signal": meta.waveform_data.signal,
        "sampling_rate": meta.sampling_rate_hz,
        "samples": meta.samples,
        "max_time": meta.max_time,
        "unit": meta.unit,
        "data_type": meta.data_type,
        "timestamp": meta.timestamp.isoformat() if meta.timestamp else None,
    }


async def get_overall_measurement_by_date(
    db: AsyncSession,
    asset_id: UUID,
    target_date: date,
    detection: str = "RMS",
) -> float | None:
    """Get the average measurement value for a specific date and detection type."""
    from sqlalchemy import func
    result = await db.execute(
        select(func.avg(OverallMeasurement.value))
        .where(
            OverallMeasurement.asset_id == asset_id,
            OverallMeasurement.detection == detection,
            cast(OverallMeasurement.time, Date) == target_date,
        )
    )
    val = result.scalar()
    return float(val) if val is not None else None


async def get_available_timestamps(
    db: AsyncSession,
    asset_id: UUID,
    data_type: str | None = None,
) -> list[str]:
    """Get all available waveform timestamps for an asset."""
    q = select(TimeWaveformMetadata.timestamp).where(
        TimeWaveformMetadata.asset_id == asset_id,
    ).distinct().order_by(TimeWaveformMetadata.timestamp)

    if data_type:
        q = q.where(TimeWaveformMetadata.data_type == data_type)

    result = await db.execute(q)
    return [r[0].isoformat() for r in result.all()]


async def get_available_data_types(
    db: AsyncSession,
    asset_id: UUID,
) -> list[str]:
    """Get distinct data types available for an asset."""
    result = await db.execute(
        select(TimeWaveformMetadata.data_type)
        .where(TimeWaveformMetadata.asset_id == asset_id)
        .distinct()
    )
    return [r[0] for r in result.all() if r[0]]
