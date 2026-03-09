"""
Matplotlib-based service for generating comparison plot images as PNG bytes.

Uses the non-interactive 'Agg' backend so plots can be rendered server-side
without a display. All public functions return raw PNG bytes suitable for
embedding in PDF reports.
"""

from __future__ import annotations

import io
from typing import Sequence

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker as mticker  # noqa: E402
import numpy as np  # noqa: E402

# ---------------------------------------------------------------------------
# Theme constants  (light / professional PDF theme)
# ---------------------------------------------------------------------------
_BG_COLOR = "#ffffff"
_PLOT_BG_COLOR = "#ffffff"
_TEXT_COLOR = "#333333"
_GRID_COLOR = "#e0e0e0"
_SPINE_COLOR = "#cccccc"
_LEGEND_EDGE = "#dddddd"
_DPI = 150


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _apply_light_theme(ax: plt.Axes) -> None:
    """Apply the standard light / professional theme to an axes instance."""
    ax.set_facecolor(_PLOT_BG_COLOR)
    ax.tick_params(colors=_TEXT_COLOR, which="both")
    ax.xaxis.label.set_color(_TEXT_COLOR)
    ax.yaxis.label.set_color(_TEXT_COLOR)
    ax.title.set_color(_TEXT_COLOR)
    ax.spines["bottom"].set_color(_SPINE_COLOR)
    ax.spines["left"].set_color(_SPINE_COLOR)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="y", color=_GRID_COLOR, linewidth=0.5, alpha=0.7)


def _fig_to_bytes(fig: plt.Figure) -> bytes:
    """Render a matplotlib figure to PNG bytes and close it."""
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(
        buf,
        format="png",
        dpi=_DPI,
        bbox_inches="tight",
        facecolor=_BG_COLOR,
    )
    plt.close(fig)
    buf.seek(0)
    return buf.getvalue()


def _grouped_bar_chart(
    labels: list[str],
    baseline_values: list[float],
    eval_values: list[float],
    baseline_color: str,
    eval_color: str,
    baseline_label: str,
    eval_label: str,
    title: str,
    y_label: str,
) -> bytes:
    """Generic grouped bar chart with two series and the light theme."""
    x = np.arange(len(labels))
    bar_width = 0.35

    fig, ax = plt.subplots(figsize=(8, 4), facecolor=_BG_COLOR)
    _apply_light_theme(ax)

    ax.bar(
        x - bar_width / 2,
        baseline_values,
        bar_width,
        label=baseline_label,
        color=baseline_color,
        edgecolor="none",
        alpha=0.9,
    )
    ax.bar(
        x + bar_width / 2,
        eval_values,
        bar_width,
        label=eval_label,
        color=eval_color,
        edgecolor="none",
        alpha=0.9,
    )

    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=10)
    ax.set_ylabel(y_label, fontsize=10)
    ax.set_title(title, fontsize=13, fontweight="bold", pad=12, color=_TEXT_COLOR)
    ax.legend(
        facecolor=_BG_COLOR,
        edgecolor=_LEGEND_EDGE,
        labelcolor=_TEXT_COLOR,
        fontsize=9,
    )

    return _fig_to_bytes(fig)


def _severity_color(pct: float) -> str:
    """Return a bar colour hex string based on severity percentage threshold."""
    if pct < 50:
        return "#4caf50"   # green
    if pct < 100:
        return "#ffeb3b"   # yellow
    if pct < 200:
        return "#ff9800"   # orange
    return "#f44336"       # red


def _bar_label_y_offset(pct_values: list[float]) -> float:
    """Return the Y offset for bar labels (2% of the maximum absolute value)."""
    if pct_values:
        return max(abs(v) for v in pct_values) * 0.02
    return 0.0


def _progression_bar_chart(
    labels: list[str],
    pct_values: list[float],
    title: str,
) -> bytes:
    """Bar chart showing % increase with severity-based colouring."""
    colors = [_severity_color(v) for v in pct_values]
    x = np.arange(len(labels))
    y_offset = _bar_label_y_offset(pct_values)

    fig, ax = plt.subplots(figsize=(8, 4), facecolor=_BG_COLOR)
    _apply_light_theme(ax)

    bars = ax.bar(x, pct_values, color=colors, edgecolor="none", alpha=0.9)

    # Percentage labels on top of each bar
    for bar, val in zip(bars, pct_values):
        y_pos = bar.get_height()
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            y_pos + y_offset,
            f"{val:.1f}%",
            ha="center",
            va="bottom",
            fontsize=9,
            fontweight="bold",
            color=_TEXT_COLOR,
        )

    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=10)
    ax.set_ylabel("Increase (%)", fontsize=10)
    ax.set_title(title, fontsize=13, fontweight="bold", pad=12, color=_TEXT_COLOR)

    return _fig_to_bytes(fig)


# ---------------------------------------------------------------------------
# Public API  — existing comparison plots (light theme)
# ---------------------------------------------------------------------------

def generate_harmonic_comparison_plot(
    baseline_harmonics: dict[str, float],
    eval_harmonics: dict[str, float],
    drive_end: str = "",
) -> bytes:
    """Grouped bar chart comparing baseline vs evaluation harmonic energy.

    Parameters
    ----------
    baseline_harmonics:
        Fault-type -> energy mapping for the baseline measurement,
        e.g. ``{"BPFO": 0.012, "BPFI": 0.034, "BSF": 0.005, "FTF": 0.002}``.
    eval_harmonics:
        Same structure for the evaluation measurement.
    drive_end:
        Optional label such as ``"DE"`` or ``"NDE"`` appended to the title.

    Returns
    -------
    bytes
        PNG image data.
    """
    all_keys = list(dict.fromkeys(
        list(baseline_harmonics.keys()) + list(eval_harmonics.keys())
    ))
    baseline_vals = [baseline_harmonics.get(k, 0.0) for k in all_keys]
    eval_vals = [eval_harmonics.get(k, 0.0) for k in all_keys]

    suffix = f" - {drive_end}" if drive_end else ""
    title = f"Harmonic Energy Comparison{suffix}"

    return _grouped_bar_chart(
        labels=all_keys,
        baseline_values=baseline_vals,
        eval_values=eval_vals,
        baseline_color="#4caf50",
        eval_color="#f44336",
        baseline_label="Baseline",
        eval_label="Current",
        title=title,
        y_label="Energy",
    )


def generate_sideband_comparison_plot(
    baseline_sidebands: dict[str, float],
    eval_sidebands: dict[str, float],
    drive_end: str = "",
) -> bytes:
    """Grouped bar chart comparing baseline vs evaluation sideband energy.

    Parameters
    ----------
    baseline_sidebands:
        Fault-type -> sideband energy mapping for the baseline measurement.
    eval_sidebands:
        Same structure for the evaluation measurement.
    drive_end:
        Optional label appended to the title.

    Returns
    -------
    bytes
        PNG image data.
    """
    all_keys = list(dict.fromkeys(
        list(baseline_sidebands.keys()) + list(eval_sidebands.keys())
    ))
    baseline_vals = [baseline_sidebands.get(k, 0.0) for k in all_keys]
    eval_vals = [eval_sidebands.get(k, 0.0) for k in all_keys]

    suffix = f" - {drive_end}" if drive_end else ""
    title = f"Sideband Energy Comparison{suffix}"

    return _grouped_bar_chart(
        labels=all_keys,
        baseline_values=baseline_vals,
        eval_values=eval_vals,
        baseline_color="#2196f3",
        eval_color="#ff9800",
        baseline_label="Baseline",
        eval_label="Current",
        title=title,
        y_label="Sideband Energy",
    )


def generate_time_domain_comparison_plot(
    baseline_stats: dict[str, float],
    eval_stats: dict[str, float],
    drive_end: str = "",
) -> bytes:
    """Grouped bar chart comparing baseline vs evaluation time-domain features.

    Parameters
    ----------
    baseline_stats:
        Feature -> value mapping, e.g.
        ``{"rms": 0.45, "peak": 1.2, "crest_factor": 2.6, "kurtosis": 3.1}``.
    eval_stats:
        Same structure for the evaluation measurement.
    drive_end:
        Optional label appended to the title.

    Returns
    -------
    bytes
        PNG image data.
    """
    _FEATURE_ORDER = ["rms", "peak", "crest_factor", "kurtosis"]
    _DISPLAY_LABELS = {
        "rms": "RMS",
        "peak": "Peak",
        "crest_factor": "Crest Factor",
        "kurtosis": "Kurtosis",
    }

    labels = [_DISPLAY_LABELS.get(k, k) for k in _FEATURE_ORDER]
    baseline_vals = [baseline_stats.get(k, 0.0) for k in _FEATURE_ORDER]
    eval_vals = [eval_stats.get(k, 0.0) for k in _FEATURE_ORDER]

    suffix = f" - {drive_end}" if drive_end else ""
    title = f"Time Domain Features Comparison{suffix}"

    return _grouped_bar_chart(
        labels=labels,
        baseline_values=baseline_vals,
        eval_values=eval_vals,
        baseline_color="#4caf50",
        eval_color="#f44336",
        baseline_label="Baseline",
        eval_label="Current",
        title=title,
        y_label="Value",
    )


# ---------------------------------------------------------------------------
# Public API  — new progression / analysis plots
# ---------------------------------------------------------------------------

def generate_harmonic_progression_plot(
    baseline_harmonics: dict[str, float],
    eval_harmonics: dict[str, float],
    drive_end: str = "",
) -> bytes:
    """Bar chart showing percentage increase per fault type for harmonics.

    Formula per fault type: ``(eval - baseline) / baseline * 100``.
    Bars are coloured by severity threshold:
    green (<50%), yellow (50-100%), orange (100-200%), red (>200%).

    Parameters
    ----------
    baseline_harmonics:
        Fault-type -> energy mapping for the baseline measurement.
    eval_harmonics:
        Same structure for the evaluation measurement.
    drive_end:
        Optional label appended to the title.

    Returns
    -------
    bytes
        PNG image data.
    """
    all_keys = list(dict.fromkeys(
        list(baseline_harmonics.keys()) + list(eval_harmonics.keys())
    ))
    pct_values: list[float] = []
    for k in all_keys:
        bl = baseline_harmonics.get(k, 0.0)
        ev = eval_harmonics.get(k, 0.0)
        if bl and bl != 0:
            pct_values.append((ev - bl) / bl * 100)
        else:
            pct_values.append(0.0)

    suffix = f" ({drive_end})" if drive_end else ""
    title = f"Harmonic Fault Progression{suffix}"

    return _progression_bar_chart(labels=all_keys, pct_values=pct_values, title=title)


def generate_sideband_progression_plot(
    baseline_sidebands: dict[str, float],
    eval_sidebands: dict[str, float],
    drive_end: str = "",
) -> bytes:
    """Bar chart showing percentage increase per fault type for sidebands.

    Same pattern as :func:`generate_harmonic_progression_plot` but for
    sideband energy values.

    Parameters
    ----------
    baseline_sidebands:
        Fault-type -> sideband energy mapping for the baseline measurement.
    eval_sidebands:
        Same structure for the evaluation measurement.
    drive_end:
        Optional label appended to the title.

    Returns
    -------
    bytes
        PNG image data.
    """
    all_keys = list(dict.fromkeys(
        list(baseline_sidebands.keys()) + list(eval_sidebands.keys())
    ))
    pct_values: list[float] = []
    for k in all_keys:
        bl = baseline_sidebands.get(k, 0.0)
        ev = eval_sidebands.get(k, 0.0)
        if bl and bl != 0:
            pct_values.append((ev - bl) / bl * 100)
        else:
            pct_values.append(0.0)

    suffix = f" ({drive_end})" if drive_end else ""
    title = f"Sideband Fault Progression{suffix}"

    return _progression_bar_chart(labels=all_keys, pct_values=pct_values, title=title)


def generate_waveform_overlay_plot(
    baseline_waveform: Sequence[float],
    eval_waveform: Sequence[float],
    sampling_rate: float,
    drive_end: str = "",
) -> bytes:
    """Time-domain overlay plot of baseline vs current waveform.

    Parameters
    ----------
    baseline_waveform:
        Array/list of amplitude values for the baseline measurement.
    eval_waveform:
        Array/list of amplitude values for the current measurement.
    sampling_rate:
        Sampling rate in Hz used to compute the time axis.
    drive_end:
        Optional label appended to the title.

    Returns
    -------
    bytes
        PNG image data.
    """
    bl = np.asarray(baseline_waveform, dtype=np.float64)
    ev = np.asarray(eval_waveform, dtype=np.float64)

    t_bl = np.arange(len(bl)) / sampling_rate
    t_ev = np.arange(len(ev)) / sampling_rate

    fig, ax = plt.subplots(figsize=(10, 4), facecolor=_BG_COLOR)
    _apply_light_theme(ax)

    ax.plot(t_bl, bl, color="#f44336", alpha=0.7, linewidth=0.8, label="Baseline")
    ax.plot(t_ev, ev, color="#2196f3", alpha=0.8, linewidth=0.8, label="Current")

    ax.set_title(
        f"{drive_end} - Acceleration Fault Comparison" if drive_end else "Acceleration Fault Comparison",
        fontsize=13,
        fontweight="bold",
        pad=12,
        color=_TEXT_COLOR,
    )
    ax.set_xlabel("Time (s)", fontsize=10)
    ax.set_ylabel("Amplitude", fontsize=10)
    ax.legend(
        facecolor=_BG_COLOR,
        edgecolor=_LEGEND_EDGE,
        labelcolor=_TEXT_COLOR,
        fontsize=9,
    )

    return _fig_to_bytes(fig)


_FFT_FAULT_COLORS = {
    "BPFO": "#4caf50",
    "BPFI": "#ff9800",
    "BSF": "#2196f3",
    "FTF": "#00bcd4",
}
_ENV_FAULT_COLORS = {
    "BPFO": "green",
    "BPFI": "red",
    "BSF": "orange",
    "FTF": "purple",
}
_HARMONICS = [1, 2, 3, 4, 5]


def _plot_fault_harmonic_lines(
    ax: plt.Axes,
    max_freq: float,
    fault_freqs_hz: dict[str, float],
    fault_colors: dict[str, str],
    label_first_only: bool = True,
) -> None:
    """Draw dashed vertical lines at fault-frequency harmonics on *ax*."""
    for fault_name, base_freq in fault_freqs_hz.items():
        color = fault_colors.get(fault_name, "#999999")
        for mult in _HARMONICS:
            freq_line = base_freq * mult
            if freq_line > max_freq:
                break
            lbl = None
            if label_first_only and mult == 1:
                lbl = fault_name
            elif not label_first_only and mult == 1:
                lbl = f"{fault_name} ({base_freq:.1f} Hz)"
            alpha = 0.6 if label_first_only else 0.7
            ax.axvline(freq_line, color=color, linestyle="--", linewidth=1.2, alpha=alpha, label=lbl)


def _plot_detected_peak_markers(
    ax: plt.Axes,
    detected_peaks: dict[str, list[dict]],
    fault_colors: dict[str, str],
) -> None:
    """Draw 'X' scatter markers at detected fault peak locations."""
    for fault_name, peaks in detected_peaks.items():
        color = fault_colors.get(fault_name, "gray")
        for peak in peaks:
            actual_freq = peak.get("actual_freq")
            amplitude = peak.get("amplitude")
            if actual_freq is not None and amplitude is not None:
                ax.scatter(
                    actual_freq, amplitude, marker="x", s=80,
                    color=color, linewidths=2, zorder=5,
                    label=f"{fault_name} Peak @ {actual_freq:.1f}Hz",
                )


def _build_envelope_spectrum_title(drive_end: str, value: float | None, dts: str | None) -> str:
    """Build the reference-style envelope spectrum title string."""
    parts = [f"{drive_end} H ENV" if drive_end else "H ENV"]
    if value is not None:
        parts.append(f"Value = {value:.4f}")
    if dts:
        parts.append(f"DTS = {dts}")
    return " | ".join(parts)


def _build_kurtogram_interpretation(max_kurtosis: float) -> list[str]:
    """Return interpretation bullet lines based on max kurtosis value."""
    if max_kurtosis > 10:
        return [
            "• Degraded bearing condition",
            "• Signal becoming more continuous",
            "• Suggests advanced fault stage",
        ]
    if max_kurtosis > 5:
        return [
            "• Developing bearing fault",
            "• Impulsive signals detected",
            "• Monitor closely",
        ]
    if max_kurtosis > 3.5:
        return [
            "• Early fault indications",
            "• Slight impulse activity",
            "• Schedule follow-up",
        ]
    return [
        "• Normal bearing condition",
        "• Low impulsive content",
        "• Continue routine monitoring",
    ]


def _annotate_kurtogram_fault_freqs(
    ax: plt.Axes,
    fault_freqs_hz: dict[str, float],
    fault_colors: dict[str, str],
    y_max: float,
) -> None:
    """Draw dashed fault-frequency lines and top-label boxes on a kurtogram axes."""
    for fault_name in ["FTF", "BSF", "BPFO", "BPFI"]:
        if fault_name not in fault_freqs_hz:
            continue
        base_freq = fault_freqs_hz[fault_name]
        color = fault_colors.get(fault_name, "#999999")
        ax.axvline(base_freq, color=color, linestyle="--", linewidth=1.5, alpha=0.9, zorder=3)
        ax.text(
            base_freq, y_max + 0.15,
            f"{fault_name}\n{base_freq:.2f}",
            ha="center", va="bottom", fontsize=9, fontweight="bold", color="black",
            bbox=dict(boxstyle="round,pad=0.3", facecolor=color, edgecolor="black", linewidth=1, alpha=0.9),
            zorder=10,
        )


def generate_fft_spectrum_plot(
    fft_freqs: Sequence[float],
    fft_amps: Sequence[float],
    fault_freqs_hz: dict[str, float],
    drive_end: str = "",
    label: str = "Baseline",
) -> bytes:
    """FFT frequency spectrum with annotated fault-frequency lines.

    Parameters
    ----------
    fft_freqs:
        Array of frequencies (Hz).
    fft_amps:
        Array of amplitudes corresponding to *fft_freqs*.
    fault_freqs_hz:
        Mapping of fault type to fundamental frequency in Hz, e.g.
        ``{"BPFO": 147.5, "BPFI": 245.0, "BSF": 103.0, "FTF": 19.3}``.
    drive_end:
        Optional label appended to the title.
    label:
        Dataset label such as ``"Baseline"`` or ``"Current"``.

    Returns
    -------
    bytes
        PNG image data.
    """
    freqs = np.asarray(fft_freqs, dtype=np.float64)
    amps = np.asarray(fft_amps, dtype=np.float64)

    fig, ax = plt.subplots(figsize=(10, 5), facecolor=_BG_COLOR)
    _apply_light_theme(ax)
    ax.grid(axis="x", color=_GRID_COLOR, linewidth=0.5, alpha=0.5)
    ax.plot(freqs, amps, color="#333333", linewidth=0.7, alpha=0.9)

    max_freq = freqs[-1] if len(freqs) > 0 else 1000
    _plot_fault_harmonic_lines(ax, max_freq, fault_freqs_hz, _FFT_FAULT_COLORS, label_first_only=False)

    title = f"{drive_end} H ENV | {label} Frequency Spectrum" if drive_end else f"H ENV | {label} Frequency Spectrum"
    ax.set_title(title, fontsize=13, fontweight="bold", pad=12, color=_TEXT_COLOR)
    ax.set_xlabel("Frequency (Hz)", fontsize=10)
    ax.set_ylabel("Amplitude (gE)", fontsize=10)
    ax.legend(facecolor=_BG_COLOR, edgecolor=_LEGEND_EDGE, labelcolor=_TEXT_COLOR, fontsize=8, loc="upper right")

    return _fig_to_bytes(fig)


def generate_envelope_spectrum_plot(
    env_freqs: Sequence[float],
    env_amps: Sequence[float],
    fault_freqs_hz: dict[str, float],
    detected_peaks: dict[str, list[dict]] | None = None,
    drive_end: str = "",
    label: str = "Baseline",
    value: float | None = None,
    dts: str | None = None,
) -> bytes:
    """Envelope spectrum plot with fault harmonics and detected peaks (matching reference format).

    This plots the envelope spectrum (Hilbert transform + FFT) with:
    - Vertical dashed lines at fault frequency harmonics (BPFO, BPFI, BSF, FTF)
    - 'X' markers for detected peaks within tolerance bands
    - Legend on right side outside plot area
    - Reference-style title format

    Parameters
    ----------
    env_freqs:
        Array of envelope spectrum frequencies (Hz).
    env_amps:
        Array of envelope spectrum amplitudes (gE peak-to-peak).
    fault_freqs_hz:
        Mapping of fault type to fundamental frequency in Hz, e.g.
        ``{"BPFO": 147.5, "BPFI": 245.0, "BSF": 103.0, "FTF": 19.3}``.
    detected_peaks:
        Optional dict from detect_fault_harmonics_advanced() containing
        detected peaks per fault type with harmonic number, expected/actual freq, amplitude.
    drive_end:
        Optional label appended to the title (e.g., "MND", "MDE").
    label:
        Dataset label such as ``"Baseline"`` or ``"Current"`` or ``"Min"`` / ``"Rank1"``.
    value:
        Optional overall envelope value to display in title
    dts:
        Optional timestamp to display in title

    Returns
    -------
    bytes
        PNG image data.
    """
    freqs = np.asarray(env_freqs, dtype=np.float64)
    amps = np.asarray(env_amps, dtype=np.float64)

    fig, ax = plt.subplots(figsize=(14, 6), facecolor=_BG_COLOR)
    _apply_light_theme(ax)
    ax.grid(True, alpha=0.3)

    label_text = f"{label} Spectrum ({drive_end})" if drive_end else f"{label} Spectrum"
    ax.plot(freqs, amps, linewidth=1.2, label=label_text, color="blue", zorder=3)

    max_freq = freqs[-1] if len(freqs) > 0 else 1000
    _plot_fault_harmonic_lines(ax, max_freq, fault_freqs_hz, _ENV_FAULT_COLORS, label_first_only=True)

    if detected_peaks:
        _plot_detected_peak_markers(ax, detected_peaks, _ENV_FAULT_COLORS)

    ax.set_title(_build_envelope_spectrum_title(drive_end, value, dts), fontsize=11, color=_TEXT_COLOR)
    ax.set_xlabel("Frequency (Hz)", fontsize=10)
    ax.set_ylabel("Amplitude (abs)", fontsize=10)

    handles, labels_list = ax.get_legend_handles_labels()
    by_label = dict(zip(labels_list, handles))
    ax.legend(
        by_label.values(), by_label.keys(),
        loc="center left", bbox_to_anchor=(1.02, 0.5),
        fontsize=8, markerscale=0.7, frameon=False,
        facecolor=_BG_COLOR, edgecolor=_LEGEND_EDGE, labelcolor=_TEXT_COLOR,
    )

    plt.tight_layout()
    return _fig_to_bytes(fig)


def _compute_kurtogram_star_position(
    matrix: np.ndarray,
    cf: np.ndarray,
    dl: np.ndarray,
    optimal_freq: float,
) -> tuple[float, float]:
    """Determine the star marker position for the kurtogram optimal band.

    Returns (star_freq, star_level).
    """
    if matrix.size > 0:
        max_idx = np.unravel_index(np.argmax(matrix), matrix.shape)
        star_level = float(dl[max_idx[0]]) if max_idx[0] < len(dl) else float(dl[len(dl) // 2])
        star_freq = float(cf[max_idx[1]]) if max_idx[1] < len(cf) else optimal_freq
    else:
        star_level = float(dl[len(dl) // 2]) if len(dl) > 0 else 0.0
        star_freq = optimal_freq
    return star_freq, star_level


def generate_kurtogram_heatmap(
    kurtogram_matrix: Sequence[Sequence[float]],
    center_freqs: Sequence[float],
    decomp_levels: Sequence[float],
    fault_freqs_hz: dict[str, float],
    optimal_freq: float,
    optimal_bw: float,
    max_kurtosis: float,
    drive_end: str = "",
    label: str = "Baseline",
) -> bytes:
    """2-D kurtogram heatmap with fault-frequency annotations (matching reference format).

    Parameters
    ----------
    kurtogram_matrix:
        2-D array of kurtosis values (rows=decomp levels, cols=center freqs).
    center_freqs:
        Array of center frequencies used as the X axis.
    decomp_levels:
        Array of decomposition levels used as the Y axis.
    fault_freqs_hz:
        Mapping of fault type to fundamental frequency in Hz.
    optimal_freq:
        Center frequency of the optimal band (marked with a star).
    optimal_bw:
        Bandwidth of the optimal band.
    max_kurtosis:
        Maximum kurtosis value (displayed in the text box).
    drive_end:
        Optional label appended to the title.
    label:
        Dataset label such as ``"Baseline"`` or ``"Current"``.

    Returns
    -------
    bytes
        PNG image data.
    """
    _KURTOGRAM_FAULT_COLORS = {
        "FTF": "#e91e63",
        "BSF": "#ffc107",
        "BPFO": "#ff9800",
        "BPFI": "#4caf50",
    }

    matrix = np.asarray(kurtogram_matrix, dtype=np.float64)
    cf = np.asarray(center_freqs, dtype=np.float64)
    dl = np.asarray(decomp_levels, dtype=np.float64)

    fig, ax = plt.subplots(figsize=(12, 7), facecolor=_BG_COLOR)
    _apply_light_theme(ax)

    pcm = ax.pcolormesh(cf, dl, matrix, cmap="RdYlGn_r", shading="auto", vmin=0)
    cbar = fig.colorbar(pcm, ax=ax, pad=0.02)
    cbar.set_label("Kurtosis Value", fontsize=11, color=_TEXT_COLOR)
    cbar.ax.tick_params(colors=_TEXT_COLOR, labelsize=10)

    star_freq, star_level = _compute_kurtogram_star_position(matrix, cf, dl, optimal_freq)

    ax.plot(star_freq, star_level, marker="*", markersize=20, color="white",
            markeredgecolor="black", markeredgewidth=1.2, zorder=5, label="Optimal Band")

    y_max = dl[-1] if len(dl) > 0 else 6
    _annotate_kurtogram_fault_freqs(ax, fault_freqs_hz, _KURTOGRAM_FAULT_COLORS, y_max)

    interpretation_lines = _build_kurtogram_interpretation(max_kurtosis)
    info_text = (
        f"INTERPRETATION:\nMax Kurtosis = {max_kurtosis:.2f}\n"
        f"Optimal Freq: {star_freq:.1f} Hz\nBandwidth: {optimal_bw} Hz\n\n"
        + "\n".join(interpretation_lines)
    )
    ax.text(
        0.98, 0.02, info_text, transform=ax.transAxes, fontsize=9,
        verticalalignment="bottom", horizontalalignment="right",
        bbox=dict(boxstyle="round,pad=0.6", facecolor="#e8f5e9", edgecolor="#2e7d32", linewidth=1.5, alpha=0.95),
        color="black", family="monospace",
    )

    suffix = f" ({drive_end})" if drive_end else ""
    ax.set_title(f"{label.upper()} - Kurtogram Analysis{suffix}", fontsize=14, fontweight="bold", pad=20, color=_TEXT_COLOR)
    ax.set_xlabel("Center Frequency (Hz)", fontsize=11, fontweight="bold")
    ax.set_ylabel("Decomposition Level (Filter Bandwidth)", fontsize=11, fontweight="bold")
    ax.legend(facecolor="white", edgecolor="black", labelcolor="black", fontsize=10, loc="upper right", framealpha=0.9)

    plt.subplots_adjust(top=0.92, bottom=0.08, left=0.08, right=0.95)
    return _fig_to_bytes(fig)
