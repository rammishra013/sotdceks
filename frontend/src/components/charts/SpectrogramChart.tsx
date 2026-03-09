import Plot from 'react-plotly.js'
import { useThemeColors } from '@/hooks/useThemeColors'

interface SpectrogramChartProps {
  frequencies: number[]
  times: number[]
  powerMatrix: number[][] // [time_idx][freq_idx]
}

export default function SpectrogramChart({
  frequencies,
  times,
  powerMatrix,
}: SpectrogramChartProps) {
  const tc = useThemeColors()

  return (
    <div className="w-full">
      <Plot
        data={[
          {
            x: times,
            y: frequencies,
            z: powerMatrix,
            type: 'heatmap',
            colorscale: 'Jet',
            colorbar: {
              title: {
                text: 'Power (dB)',
                font: { color: tc.muted, size: 11 },
              },
              tickfont: { color: tc.muted },
            },
          },
        ]}
        layout={{
          autosize: true,
          height: 500,
          paper_bgcolor: tc.paperBg,
          plot_bgcolor: tc.plotBg,
          font: { color: tc.muted, size: 12 },
          margin: { l: 60, r: 30, t: 40, b: 50 },
          xaxis: {
            title: { text: 'Time (s)', font: { color: tc.muted, size: 11 } },
            gridcolor: tc.gridLine,
            zerolinecolor: tc.zeroLine,
            tickfont: { color: tc.muted },
          },
          yaxis: {
            title: {
              text: 'Frequency (Hz)',
              font: { color: tc.muted, size: 11 },
            },
            gridcolor: tc.gridLine,
            zerolinecolor: tc.zeroLine,
            tickfont: { color: tc.muted },
          },
        }}
        config={{
          responsive: true,
          displaylogo: false,
          modeBarButtonsToRemove: ['lasso2d', 'select2d'],
        }}
        useResizeHandler
        style={{ width: '100%' }}
      />
    </div>
  )
}
