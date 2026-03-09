import Plot from 'react-plotly.js'
import { useThemeColors } from '@/hooks/useThemeColors'

interface TimeDomainFeatures {
  rms: number
  peak: number
  crest_factor: number
  kurtosis: number
}

interface Props {
  driveEnd: string
  baselineFeatures: TimeDomainFeatures
  evalFeatures: TimeDomainFeatures
}

const FEATURE_LABELS: Record<keyof TimeDomainFeatures, string> = {
  rms: 'RMS',
  peak: 'Peak',
  crest_factor: 'Crest Factor',
  kurtosis: 'Kurtosis',
}

export default function TimeDomainFeaturesChart({
  driveEnd,
  baselineFeatures,
  evalFeatures,
}: Props) {
  const tc = useThemeColors()

  if (!baselineFeatures || !evalFeatures) {
    return (
      <div className="card">
        <p className="text-v-muted text-sm">No time-domain features available</p>
      </div>
    )
  }

  const featureKeys = Object.keys(FEATURE_LABELS) as Array<keyof TimeDomainFeatures>
  const labels = featureKeys.map((key) => FEATURE_LABELS[key])
  const baselineValues = featureKeys.map((key) => baselineFeatures[key] || 0)
  const evalValues = featureKeys.map((key) => evalFeatures[key] || 0)

  return (
    <div className="card">
      <h3 className="text-sm font-semibold text-v-text mb-2">
        Time Domain Features Comparison - {driveEnd}
      </h3>
      <Plot
        data={[
          {
            x: labels,
            y: baselineValues,
            type: 'bar',
            name: 'Baseline',
            marker: { color: tc.green },
            text: baselineValues.map((v) => v.toFixed(3)),
            textposition: 'outside',
            textfont: { size: 10 },
          },
          {
            x: labels,
            y: evalValues,
            type: 'bar',
            name: 'Current',
            marker: { color: tc.red },
            text: evalValues.map((v) => v.toFixed(3)),
            textposition: 'outside',
            textfont: { size: 10 },
          },
        ]}
        layout={{
          barmode: 'group',
          paper_bgcolor: tc.paperBg,
          plot_bgcolor: tc.plotBg,
          font: { color: tc.muted, size: 11 },
          margin: { t: 40, r: 30, b: 60, l: 60 },
          xaxis: {
            title: { text: 'Feature', font: { size: 12 } },
            gridcolor: tc.gridLine,
          },
          yaxis: {
            title: { text: 'Value', font: { size: 12 } },
            gridcolor: tc.gridLine,
            showgrid: true,
          },
          legend: {
            orientation: 'h',
            y: -0.2,
            font: { size: 10 },
          },
          autosize: true,
          height: 350,
        }}
        config={{ responsive: true, displayModeBar: false }}
        useResizeHandler
        style={{ width: '100%' }}
      />
    </div>
  )
}
