import Plot from 'react-plotly.js'
import type { HarmonicDetail } from '../../types/analysis'
import { useThemeColors } from '@/hooks/useThemeColors'

interface Props {
  faultCode: string
  harmonics: HarmonicDetail[]
}

export default function HarmonicComparisonChart({ faultCode, harmonics }: Props) {
  const tc = useThemeColors()

  if (!harmonics.length) return null

  const labels = harmonics.map((h) => `${h.harmonic}x (${h.expected_freq.toFixed(1)} Hz)`)
  const baselineAmps = harmonics.map((h) => h.baseline_amplitude)
  const evalAmps = harmonics.map((h) => h.eval_amplitude)

  return (
    <div className="card">
      <h3 className="text-sm font-semibold text-v-text mb-2">{faultCode} — Harmonic Comparison</h3>
      <Plot
        data={[
          {
            x: labels,
            y: baselineAmps,
            type: 'bar',
            name: 'Baseline',
            marker: { color: tc.green },
          },
          {
            x: labels,
            y: evalAmps,
            type: 'bar',
            name: 'Evaluation',
            marker: { color: tc.red },
          },
        ]}
        layout={{
          barmode: 'group',
          paper_bgcolor: tc.paperBg,
          plot_bgcolor: tc.plotBg,
          font: { color: tc.muted, size: 11 },
          margin: { t: 30, r: 20, b: 60, l: 60 },
          xaxis: { title: { text: 'Harmonic' }, gridcolor: tc.gridLine },
          yaxis: { title: { text: 'Amplitude' }, gridcolor: tc.gridLine },
          legend: { orientation: 'h', y: -0.25 },
          autosize: true,
          height: 300,
        }}
        config={{ responsive: true, displayModeBar: false }}
        useResizeHandler
        style={{ width: '100%' }}
      />
    </div>
  )
}
