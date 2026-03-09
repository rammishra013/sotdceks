import { useMemo } from 'react'
import Plot from 'react-plotly.js'
import { useThemeColors } from '@/hooks/useThemeColors'

interface Props {
  frequencies: number[]
  bandwidthLabels: string[]
  kurtosisMatrix: number[][]
  faultFreqsHz: Record<string, number>
  label: string
  driveEnd?: string
}

const FAULT_COLORS: Record<string, string> = {
  BPFO: '#4caf50',
  BPFI: '#ff9800',
  BSF: '#2196f3',
  FTF: '#00bcd4',
}

export default function KurtogramHeatmap({
  frequencies,
  bandwidthLabels,
  kurtosisMatrix,
  faultFreqsHz,
  label,
  driveEnd = '',
}: Props) {
  const tc = useThemeColors()

  const plotData = useMemo(() => {
    if (!kurtosisMatrix || kurtosisMatrix.length === 0 || !frequencies || frequencies.length === 0) {
      return []
    }

    // Main heatmap trace
    const heatmap = {
      type: 'heatmap' as const,
      x: frequencies,
      y: bandwidthLabels.map((_, idx) => `Level ${idx}`),
      z: kurtosisMatrix,
      colorscale: 'RdYlGn',
      reversescale: true,
      colorbar: {
        title: {
          text: 'Kurtosis',
          side: 'right' as const,
          font: { color: tc.muted },
        },
        tickfont: { color: tc.muted },
        thickness: 15,
        len: 0.8,
      },
      hovertemplate: 'Frequency: %{x:.1f} Hz<br>Level: %{y}<br>Kurtosis: %{z:.4f}<extra></extra>',
    }

    return [heatmap]
  }, [frequencies, bandwidthLabels, kurtosisMatrix, tc])

  const shapes = useMemo(() => {
    return Object.entries(faultFreqsHz || {}).map(([faultName, freq]) => ({
      type: 'line' as const,
      x0: freq,
      x1: freq,
      y0: 0,
      y1: 1,
      yref: 'paper' as const,
      line: {
        color: FAULT_COLORS[faultName] || '#999999',
        width: 2,
        dash: 'dash' as const,
      },
    }))
  }, [faultFreqsHz])

  const annotations = useMemo(() => {
    return Object.entries(faultFreqsHz || {}).map(([faultName, freq], idx) => ({
      x: freq,
      y: 1,
      yref: 'paper' as const,
      text: `${faultName}`,
      showarrow: false,
      font: {
        size: 10,
        color: FAULT_COLORS[faultName] || '#999999',
      },
      xanchor: 'center' as const,
      yanchor: 'bottom' as const,
      yshift: 5 + idx * 15,
    }))
  }, [faultFreqsHz])

  const layout = {
    title: {
      text: `Kurtogram: ${label}${driveEnd ? ` - ${driveEnd}` : ''}`,
      font: { size: 14, color: tc.text },
    },
    xaxis: {
      title: { text: 'Frequency (Hz)', font: { color: tc.muted } },
      gridcolor: tc.gridLine,
      color: tc.muted,
      tickfont: { color: tc.muted },
    },
    yaxis: {
      title: { text: 'Decomposition Level', font: { color: tc.muted } },
      gridcolor: tc.gridLine,
      color: tc.muted,
      tickfont: { color: tc.muted },
    },
    paper_bgcolor: tc.paperBg,
    plot_bgcolor: tc.plotBg,
    font: { color: tc.muted },
    shapes,
    annotations,
    margin: { t: 60, b: 60, l: 80, r: 120 },
    height: 400,
  }

  if (plotData.length === 0) {
    return (
      <div className="card flex items-center justify-center py-16 text-v-muted">
        <p>No kurtogram data available</p>
      </div>
    )
  }

  return (
    <div className="card">
      <Plot
        data={plotData}
        layout={layout}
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
