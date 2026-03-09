import Plot from 'react-plotly.js'
import type { EnvelopeSpectrumData, DetectedPeak } from '../../types/analysis'
import { useThemeColors } from '@/hooks/useThemeColors'

interface Props {
  driveEnd: string
  label: string // "Baseline (Min)" or "Current (Rank 1)"
  spectrumData: EnvelopeSpectrumData
  faultFreqsHz: Record<string, number>
  detectedPeaks?: Record<string, DetectedPeak[]> | null
  rmsValue?: number | null   // e.g. 0.7864 — shown as "Value" in title
  date?: string | null       // ISO date string — shown as "DTS"
}

// Match reference colors with alpha=0.6 (same as matplotlib axvline alpha)
const FAULT_COLORS: Record<string, string> = {
  BPFO: 'rgba(0, 160, 0, 0.7)',
  BPFI: 'rgba(220, 0, 0, 0.7)',
  BSF:  'rgba(255, 140, 0, 0.7)',
  FTF:  'rgba(140, 0, 200, 0.7)',
}
// Solid colors for markers and legend entries
const FAULT_SOLID: Record<string, string> = {
  BPFO: '#00a000',
  BPFI: '#dc0000',
  BSF:  '#ff8c00',
  FTF:  '#8c00c8',
}

export default function EnvelopeSpectrumChart({
  driveEnd,
  label,
  spectrumData,
  faultFreqsHz,
  detectedPeaks,
  rmsValue,
  date,
}: Props) {
  const tc = useThemeColors()

  if (!spectrumData?.frequencies?.length || !spectrumData?.spectrum?.length) {
    return (
      <div className="card">
        <p className="text-v-muted text-sm">No envelope spectrum data available</p>
      </div>
    )
  }

  const { frequencies, spectrum } = spectrumData

  // Main spectrum trace — plain thin blue line, matching the reference matplotlib plot
  const traces: any[] = [
    {
      x: frequencies,
      y: spectrum,
      type: 'scatter',
      mode: 'lines',
      name: `${label} Spectrum (${driveEnd})`,
      line: { color: '#1976d2', width: 1 },
      hovertemplate: 'Frequency: %{x:.2f} Hz<br>Amplitude: %{y:.4f}<extra></extra>',
    },
  ]

  // Add vertical lines for fault frequency harmonics
  const maxFreq = frequencies[frequencies.length - 1]
  const shapes: any[] = []

  // Track which fault types we've added to legend (only add once for dashed lines)
  const addedFaultLines: Record<string, boolean> = {}

  Object.entries(faultFreqsHz).forEach(([faultName, baseFreq]) => {
    const color = FAULT_COLORS[faultName] || '#999999'

    // Add 5 harmonics per fault type
    for (let h = 1; h <= 5; h++) {
      const freqLine = baseFreq * h
      if (freqLine > maxFreq) break

      shapes.push({
        type: 'line',
        x0: freqLine,
        x1: freqLine,
        y0: 0,
        y1: 1,
        yref: 'paper',
        line: {
          color,
          width: 1.5,
          dash: 'dash',
        },
      })
    }

    // Add a single trace for the dashed line legend entry (first harmonic only)
    if (!addedFaultLines[faultName]) {
      const solidColor = FAULT_SOLID[faultName] || '#999999'
      traces.push({
        x: [null],
        y: [null],
        type: 'scatter',
        mode: 'lines',
        name: faultName,
        line: { color: solidColor, dash: 'dash', width: 1.5 },
        showlegend: true,
      })
      addedFaultLines[faultName] = true
    }
  })

  // Add detected peak markers with X (matching reference scatter markers)
  if (detectedPeaks) {
    Object.entries(detectedPeaks).forEach(([faultName, peaks]) => {
      const solidColor = FAULT_SOLID[faultName] || '#999999'

      peaks.forEach((peak) => {
        if (peak.actual_freq !== undefined && peak.amplitude !== undefined) {
          traces.push({
            x: [peak.actual_freq],
            y: [peak.amplitude],
            type: 'scatter',
            mode: 'markers',
            name: `${faultName} Peak @ ${peak.actual_freq.toFixed(1)}Hz`,
            marker: {
              color: solidColor,
              size: 9,
              symbol: 'x',
              line: { color: solidColor, width: 2 },
            },
            showlegend: true,
          })
        }
      })
    })
  }

  // Build title exactly like reference: "MND H ENV | Value = 0.7864 | DTS = 2024-11-12 15:26:00"
  const valueStr = rmsValue != null ? ` | Value = ${rmsValue.toFixed(4)}` : ''
  const dtsStr = date ? ` | DTS = ${date.replace('T', ' ').slice(0, 19)}` : ''
  const chartTitle = `${driveEnd} H ENV${valueStr}${dtsStr}`

  return (
    <div className="card">
      <Plot
        data={traces}
        layout={{
          title: {
            text: chartTitle,
            font: { size: 13, color: tc.text },
            x: 0.5,
            xanchor: 'center',
          },
          paper_bgcolor: tc.paperBg,
          plot_bgcolor: tc.plotBg,
          font: { color: tc.muted, size: 10 },
          margin: { t: 50, r: 260, b: 60, l: 70 },
          xaxis: {
            title: { text: 'Frequency (Hz)', font: { size: 11 } },
            gridcolor: tc.gridLine,
            showgrid: true,
            range: [0, Math.max(...frequencies)],
          },
          yaxis: {
            title: { text: 'Amplitude (abs)', font: { size: 11 } },
            gridcolor: tc.gridLine,
            showgrid: true,
          },
          shapes,
          hovermode: 'closest',
          autosize: true,
          height: 450,
          legend: {
            x: 1.02,
            y: 0.5,
            xanchor: 'left',
            yanchor: 'middle',
            font: { size: 9 },
            bgcolor: 'rgba(0,0,0,0)',
          },
        }}
        config={{
          responsive: true,
          displayModeBar: true,
          displaylogo: false,
          modeBarButtonsToRemove: ['lasso2d', 'select2d'],
        }}
        useResizeHandler
        style={{ width: '100%' }}
      />
    </div>
  )
}
