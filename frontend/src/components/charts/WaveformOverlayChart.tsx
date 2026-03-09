import Plot from 'react-plotly.js'
import { useThemeColors } from '@/hooks/useThemeColors'

interface Props {
  driveEnd: string
  baselineWaveform: number[]
  evalWaveform: number[]
  samplingRate: number
  baselineLabel?: string
  evalLabel?: string
}

export default function WaveformOverlayChart({
  driveEnd,
  baselineWaveform,
  evalWaveform,
  samplingRate,
  baselineLabel = 'Baseline',
  evalLabel = 'Current',
}: Props) {
  const tc = useThemeColors()

  if (!baselineWaveform?.length || !evalWaveform?.length) {
    return (
      <div className="card">
        <p className="text-v-muted text-sm">No waveform data available for comparison</p>
      </div>
    )
  }

  // Generate time axis for both waveforms
  const baselineTime = Array.from({ length: baselineWaveform.length }, (_, i) => i / samplingRate)
  const evalTime = Array.from({ length: evalWaveform.length }, (_, i) => i / samplingRate)

  const traces: any[] = [
    {
      x: baselineTime,
      y: baselineWaveform,
      type: 'scatter',
      mode: 'lines',
      name: baselineLabel,
      line: { color: tc.green, width: 1.5 },
      opacity: 0.8,
    },
    {
      x: evalTime,
      y: evalWaveform,
      type: 'scatter',
      mode: 'lines',
      name: evalLabel,
      line: { color: tc.red, width: 1.5 },
      opacity: 0.8,
    },
  ]

  return (
    <div className="card">
      <h3 className="text-sm font-semibold text-v-text mb-2">
        {driveEnd} - Acceleration Fault Comparison
      </h3>
      <Plot
        data={traces}
        layout={{
          paper_bgcolor: tc.paperBg,
          plot_bgcolor: tc.plotBg,
          font: { color: tc.muted, size: 11 },
          margin: { t: 40, r: 40, b: 60, l: 70 },
          xaxis: {
            title: { text: 'Time (s)', font: { size: 12 } },
            gridcolor: tc.gridLine,
            showgrid: true,
          },
          yaxis: {
            title: { text: 'Amplitude', font: { size: 12 } },
            gridcolor: tc.gridLine,
            showgrid: true,
            zeroline: true,
            zerolinecolor: tc.zeroLine,
            zerolinewidth: 1,
          },
          hovermode: 'x unified',
          autosize: true,
          height: 350,
          legend: {
            orientation: 'h',
            y: -0.2,
            font: { size: 10 },
          },
        }}
        config={{ responsive: true, displayModeBar: true }}
        useResizeHandler
        style={{ width: '100%' }}
      />
    </div>
  )
}
