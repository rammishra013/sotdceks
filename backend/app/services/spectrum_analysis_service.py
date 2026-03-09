"""
Enhanced spectrum analysis service for envelope spectrum extraction and fault detection.

This service extends the existing analysis_service.py with envelope spectrum
capabilities matching the reference system implementation.
"""

import numpy as np
from scipy.signal import hilbert, butter, filtfilt
from typing import Dict, List, Tuple, Optional
import pandas as pd


_COL_MAX_AMP = "Result (Max Amplitude)"
_COL_AVG_AMP = "Average Amplitude"


def _safe_float(value: float) -> float:
    """Convert numpy float to Python float, replacing NaN/Inf with 0.0."""
    if np.isnan(value) or np.isinf(value):
        return 0.0
    return float(value)


def extract_envelope_spectrum(
    waveform: np.ndarray,
    fs: float,
    max_freq: float = 1000,
    highpass_freq: float = 1000
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Extract envelope spectrum from acceleration waveform using Hilbert transform.

    This is the standard approach for bearing fault detection:
    1. High-pass filter to remove low-frequency components
    2. Hilbert transform to extract envelope
    3. FFT of envelope to get envelope spectrum

    Args:
        waveform: Time-domain acceleration signal
        fs: Sampling frequency (Hz)
        max_freq: Maximum frequency to return (Hz)
        highpass_freq: High-pass filter cutoff (Hz) - typically 1000 Hz for bearings

    Returns:
        frequencies: Frequency bins (Hz)
        spectrum: Envelope spectrum magnitudes (g envelope peak-to-peak)
    """
    if len(waveform) == 0:
        return np.array([0.0]), np.array([0.0])

    # Remove DC offset
    signal = waveform - np.mean(waveform)

    # High-pass filter to focus on bearing fault frequencies
    # Bearings typically generate impacts in 1-10 kHz range
    nyquist = 0.5 * fs
    if highpass_freq < nyquist:
        sos = butter(4, highpass_freq / nyquist, btype='high', output='sos')
        signal = filtfilt(sos[0], sos[1], signal, padtype='odd', padlen=3*(max(len(sos[0]), len(sos[1]))-1))

    # Hilbert transform to extract envelope
    analytic_signal = hilbert(signal)
    envelope = np.abs(analytic_signal)

    # Remove DC component from envelope
    envelope = envelope - np.mean(envelope)

    # Compute FFT of envelope
    n = len(envelope)
    window = np.hanning(n)
    envelope_windowed = envelope * window

    fft_vals = np.fft.rfft(envelope_windowed)
    frequencies = np.fft.rfftfreq(n, d=1.0/fs)
    spectrum = np.abs(fft_vals) * 2.0 / n  # Scale to peak-to-peak

    # Filter to max frequency
    if max_freq > 0:
        mask = frequencies <= max_freq
        frequencies = frequencies[mask]
        spectrum = spectrum[mask]

    return frequencies, spectrum


def detect_fault_harmonics_advanced(
    frequencies: np.ndarray,
    spectrum: np.ndarray,
    fault_freqs: Dict[str, float],
    n_harmonics: int = 5,
    tolerance_percent: float = 0.02
) -> Dict[str, List[Dict]]:
    """
    Detect fault frequency harmonics in spectrum with tolerance bands.

    Args:
        frequencies: Frequency bins
        spectrum: Spectrum amplitudes
        fault_freqs: Dict like {"BPFO": 153.4, "BPFI": 243.9, "BSF": 103.2, "FTF": 19.3}
        n_harmonics: Number of harmonics to check (1x through Nx)
        tolerance_percent: Frequency tolerance as fraction (e.g. 0.02 = 2%)

    Returns:
        Dict with detected peaks for each fault type:
        {
            "BPFO": [
                {
                    "harmonic": 1,
                    "expected_freq": 153.4,
                    "actual_freq": 153.2,
                    "amplitude": 0.0234,
                    "within_tolerance": True
                },
                ...
            ],
            ...
        }
    """
    detected = {}

    if len(frequencies) < 2:
        return detected

    freq_resolution = frequencies[1] - frequencies[0]

    for fault_name, base_freq in fault_freqs.items():
        harmonics = []

        for h in range(1, n_harmonics + 1):
            expected_freq = base_freq * h

            # Skip if beyond Nyquist
            if expected_freq > frequencies[-1]:
                continue

            # Define search window with tolerance
            tolerance = max(tolerance_percent * expected_freq, freq_resolution)
            mask = (frequencies >= expected_freq - tolerance) & (frequencies <= expected_freq + tolerance)

            if not np.any(mask):
                continue

            # Find peak in tolerance band
            freq_band = frequencies[mask]
            spec_band = spectrum[mask]
            peak_idx = np.argmax(spec_band)

            actual_freq = _safe_float(freq_band[peak_idx])
            amplitude = _safe_float(spec_band[peak_idx])

            harmonics.append({
                "harmonic": h,
                "expected_freq": _safe_float(expected_freq),
                "actual_freq": actual_freq,
                "amplitude": amplitude,
                "within_tolerance": bool(abs(actual_freq - expected_freq) <= tolerance)
            })

        detected[fault_name] = harmonics

    return detected


def calculate_harmonic_energy(
    frequencies: np.ndarray,
    spectrum: np.ndarray,
    fault_freq: float,
    n_harmonics: int = 5,
    tolerance_percent: float = 0.02
) -> float:
    """
    Calculate total energy (sum of amplitudes) for fault harmonics.

    This matches the reference system's approach for Parameters C-F (individual faults)
    and Parameter G (total harmonic energy).

    Args:
        frequencies: Frequency bins
        spectrum: Spectrum amplitudes
        fault_freq: Base fault frequency (Hz)
        n_harmonics: Number of harmonics to sum
        tolerance_percent: Search tolerance around expected frequency

    Returns:
        Total harmonic energy (sum of peak amplitudes)
    """
    if len(frequencies) < 2:
        return 0.0

    freq_resolution = frequencies[1] - frequencies[0]
    total_energy = 0.0

    for h in range(1, n_harmonics + 1):
        expected_freq = fault_freq * h

        if expected_freq > frequencies[-1]:
            break

        tolerance = max(tolerance_percent * expected_freq, freq_resolution)
        mask = (frequencies >= expected_freq - tolerance) & (frequencies <= expected_freq + tolerance)

        if np.any(mask):
            # Sum all energy in tolerance band (or take max, depending on approach)
            # Reference uses max amplitude from tolerance band
            total_energy += _safe_float(np.max(spectrum[mask]))

    return _safe_float(total_energy)


def calculate_sideband_energy(
    frequencies: np.ndarray,
    spectrum: np.ndarray,
    central_freq: float,
    running_speed: float,
    n_harmonics: int = 3
) -> float:
    """
    Calculate sideband modulation energy around central frequency.

    Sidebands appear at central_freq ± running_speed when bearing fault
    creates amplitude modulation. This implements Parameter H from reference.

    Args:
        frequencies: Frequency bins
        spectrum: Spectrum amplitudes
        central_freq: Central frequency (Hz), typically BPFI
        running_speed: Shaft running speed (Hz)
        n_harmonics: Number of harmonics to check (typically 3)

    Returns:
        Average sideband energy across harmonics
    """
    if len(frequencies) < 2:
        return 0.0

    sideband_energies = []

    for h in range(1, n_harmonics + 1):
        central = central_freq * h
        left_sb = central - running_speed
        right_sb = central + running_speed

        # Get amplitude at left sideband
        if left_sb >= frequencies[0] and left_sb <= frequencies[-1]:
            idx_left = np.abs(frequencies - left_sb).argmin()
            amp_left = _safe_float(spectrum[idx_left])
        else:
            amp_left = 0.0

        # Get amplitude at right sideband
        if right_sb >= frequencies[0] and right_sb <= frequencies[-1]:
            idx_right = np.abs(frequencies - right_sb).argmin()
            amp_right = _safe_float(spectrum[idx_right])
        else:
            amp_right = 0.0

        # Average of left and right sideband
        avg_amp = (amp_left + amp_right) / 2.0
        sideband_energies.append(avg_amp)

    # Return sum of average sideband energies across harmonics
    return _safe_float(np.sum(sideband_energies))


def save_harmonic_table(
    frequencies: np.ndarray,
    spectrum: np.ndarray,
    fault_name: str,
    fault_freq: float,
    _running_speed: float,
    n_harmonics: int = 5,
    tolerance_percent: float = 0.02,
    output_path: str = None
) -> pd.DataFrame:
    """
    Generate harmonic table matching reference system format.

    Table columns:
    - Harmonic number
    - Expected frequency (as per fault frequency)
    - Amplitude at expected frequency
    - Adjacent frequencies within tolerance
    - Adjacent amplitudes
    - Maximum amplitude to consider

    Args:
        frequencies: Frequency bins
        spectrum: Spectrum amplitudes
        fault_name: Fault type (BPFO, BPFI, BSF, FTF)
        fault_freq: Base fault frequency
        running_speed: Running speed (for reference)
        n_harmonics: Number of harmonics
        tolerance_percent: Tolerance for adjacent search
        output_path: Optional CSV path to save

    Returns:
        DataFrame with harmonic analysis
    """
    rows = []
    freq_resolution = frequencies[1] - frequencies[0] if len(frequencies) > 1 else 1.0

    for h in range(1, n_harmonics + 1):
        expected_freq = fault_freq * h

        if expected_freq > frequencies[-1]:
            break

        # Amplitude at exact expected frequency
        idx_expected = np.abs(frequencies - expected_freq).argmin()
        amp_expected = spectrum[idx_expected]

        # Search within tolerance for maximum
        tolerance = max(tolerance_percent * expected_freq, freq_resolution)
        mask = (frequencies >= expected_freq - tolerance) & (frequencies <= expected_freq + tolerance)

        if np.any(mask):
            freq_band = frequencies[mask]
            spec_band = spectrum[mask]
            peak_idx = np.argmax(spec_band)
            adj_freq = freq_band[peak_idx]
            adj_amp = spec_band[peak_idx]
        else:
            adj_freq = None
            adj_amp = None

        # Choose maximum
        max_amp = amp_expected if adj_amp is None else max(amp_expected, adj_amp)

        rows.append({
            "Harmonic": h,
            f"{fault_name} Expected (Hz)": f"{expected_freq:.2f}",
            f"Amplitude at Expected": f"{amp_expected:.4f}",
            "Adjacent Freq (within 2%)": f"{adj_freq:.2f}" if adj_freq is not None else "-",
            "Adjacent Amplitude": f"{adj_amp:.4f}" if adj_amp is not None else "-",
            _COL_MAX_AMP: f"{max_amp:.4f}"
        })

    # Add sum row
    total = sum(float(r[_COL_MAX_AMP]) for r in rows)
    rows.append({
        "Harmonic": "SUM",
        f"{fault_name} Expected (Hz)": "-",
        f"Amplitude at Expected": "-",
        "Adjacent Freq (within 2%)": "-",
        "Adjacent Amplitude": "-",
        _COL_MAX_AMP: f"{total:.4f}"
    })

    df = pd.DataFrame(rows)

    if output_path:
        df.to_csv(output_path, index=False)

    return df


def _get_sideband_amplitude(
    frequencies: np.ndarray,
    spectrum: np.ndarray,
    target_freq: float,
) -> tuple[float, float]:
    """Return (actual_freq, amplitude) for target_freq, or (nan, nan) if out of range."""
    if target_freq < frequencies[0] or target_freq > frequencies[-1]:
        return np.nan, np.nan
    idx = np.abs(frequencies - target_freq).argmin()
    return float(frequencies[idx]), float(spectrum[idx])


def save_sideband_table(
    frequencies: np.ndarray,
    spectrum: np.ndarray,
    _fault_name: str,
    fault_freq: float,
    running_speed: float,
    n_harmonics: int = 3,
    output_path: str = None
) -> pd.DataFrame:
    """
    Generate sideband table matching reference system format.

    Table columns:
    - Harmonic number
    - Central frequency
    - Left sideband (central - speed)
    - Right sideband (central + speed)
    - Left amplitude
    - Right amplitude
    - Average amplitude

    Args:
        frequencies: Frequency bins
        spectrum: Spectrum amplitudes
        fault_name: Fault type
        fault_freq: Base fault frequency
        running_speed: Shaft speed (Hz)
        n_harmonics: Number of harmonics (typically 3)
        output_path: Optional CSV path

    Returns:
        DataFrame with sideband analysis
    """
    rows = []

    for h in range(1, n_harmonics + 1):
        central = fault_freq * h
        freq_left, amp_left = _get_sideband_amplitude(frequencies, spectrum, central - running_speed)
        freq_right, amp_right = _get_sideband_amplitude(frequencies, spectrum, central + running_speed)

        avg_amp = np.nanmean([amp_left, amp_right])

        rows.append({
            "Harmonic": h,
            "Central Frequency (Hz)": f"{central:.2f}",
            "Left Sideband (Hz)": f"{freq_left:.2f}" if not np.isnan(freq_left) else "-",
            "Right Sideband (Hz)": f"{freq_right:.2f}" if not np.isnan(freq_right) else "-",
            "Left Amplitude": f"{amp_left:.4f}" if not np.isnan(amp_left) else "-",
            "Right Amplitude": f"{amp_right:.4f}" if not np.isnan(amp_right) else "-",
            _COL_AVG_AMP: f"{avg_amp:.4f}"
        })

    # Add sum row
    total = sum(float(r[_COL_AVG_AMP]) for r in rows)
    rows.append({
        "Harmonic": "SUM",
        "Central Frequency (Hz)": "-",
        "Left Sideband (Hz)": "-",
        "Right Sideband (Hz)": "-",
        "Left Amplitude": "-",
        "Right Amplitude": "-",
        _COL_AVG_AMP: f"{total:.4f}"
    })

    df = pd.DataFrame(rows)

    if output_path:
        df.to_csv(output_path, index=False)

    return df
