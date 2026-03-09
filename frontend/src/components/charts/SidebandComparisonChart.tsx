import Plot from 'react-plotly.js'
import type { SidebandDetail } from '../../types/analysis'
import { useThemeColors } from '@/hooks/useThemeColors'

interface Props {
  faultCode: string
  sidebands: SidebandDetail[]
}

export default function SidebandComparisonChart({ faultCode, sidebands }: Props) {
  const tc = useThemeColors()

  if (!sidebands.length) return null

  const labels = sidebands.map((s) => `Harm ${s.harmonic} (${s.central_freq.toFixed(1)} Hz)`)
  const baselineAmps = sidebands.map((s) => s.baseline_avg_amp)
  const evalAmps = sidebands.map((s) => s.eval_avg_amp)

  return (
    <div className="card">
      <h3 className="text-sm font-semibold text-v-text mb-2">{faultCode} — Sideband Comparison</h3>
      <Plot
        data={[
          {
            x: labels,
            y: baselineAmps,
            type: 'bar',
            name: 'Baseline',
            marker: { color: tc.blue },
          },
          {
            x: labels,
            y: evalAmps,
            type: 'bar',
            name: 'Evaluation',
            marker: { color: tc.orange },
          },
        ]}
        layout={{
          barmode: 'group',
          paper_bgcolor: tc.paperBg,
          plot_bgcolor: tc.plotBg,
          font: { color: tc.muted, size: 11 },
          margin: { t: 30, r: 20, b: 60, l: 60 },
          xaxis: { title: { text: 'Sideband' }, gridcolor: tc.gridLine },
          yaxis: { title: { text: 'Avg Amplitude' }, gridcolor: tc.gridLine },
          legend: { orientation: 'h', y: -0.25 },
          autosize: true,
          height: 280,
        }}
        config={{ responsive: true, displayModeBar: false }}
        useResizeHandler
        style={{ width: '100%' }}
      />
    </div>
  )
}
