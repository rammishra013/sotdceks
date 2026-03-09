import Plot from 'react-plotly.js'
import { useThemeColors } from '@/hooks/useThemeColors'

interface WaterfallChartProps {
  frequencies: number[]
  timestamps: string[]
  amplitudesMatrix: number[][] // [timestamp_idx][freq_idx]
  unit: string
  mode: '2d' | '3d'
}

export default function WaterfallChart({
  frequencies,
  timestamps,
  amplitudesMatrix,
  unit,
  mode,
}: WaterfallChartProps) {
  const tc = useThemeColors()

  const shortDates = timestamps.map((ts) => {
    const d = new Date(ts)
    return d.toLocaleDateString(undefined, { month: 'short', day: 'numeric' })
  })

  if (mode === '3d') {
    const timeIndices = timestamps.map((_, i) => i)

    return (
      <div className="w-full">
        <Plot
          data={[
            {
              x: frequencies,
              y: timeIndices,
              z: amplitudesMatrix,
              type: 'surface',
              colorscale: 'Viridis',
            },
          ]}
          layout={{
            autosize: true,
            height: 600,
            paper_bgcolor: tc.paperBg,
            plot_bgcolor: tc.plotBg,
            font: { color: tc.muted, size: 12 },
            margin: { l: 20, r: 20, t: 40, b: 20 },
            scene: {
              xaxis: {
                title: { text: 'Frequency (Hz)', font: { color: tc.muted, size: 11 } },
                gridcolor: tc.gridLine,
                backgroundcolor: tc.plotBg,
              },
              yaxis: {
                title: { text: 'Time Index', font: { color: tc.muted, size: 11 } },
                gridcolor: tc.gridLine,
                backgroundcolor: tc.plotBg,
              },
              zaxis: {
                title: {
                  text: `Amplitude (${unit})`,
                  font: { color: tc.muted, size: 11 },
                },
                gridcolor: tc.gridLine,
                backgroundcolor: tc.plotBg,
              },
              bgcolor: tc.plotBg,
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

  // 2D heatmap mode
  return (
    <div className="w-full">
      <Plot
        data={[
          {
            x: frequencies,
            y: shortDates,
            z: amplitudesMatrix,
            type: 'heatmap',
            colorscale: 'Viridis',
            colorbar: {
              title: {
                text: unit,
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
          margin: { l: 100, r: 30, t: 40, b: 50 },
          xaxis: {
            title: { text: 'Frequency (Hz)', font: { color: tc.muted, size: 11 } },
            gridcolor: tc.gridLine,
            zerolinecolor: tc.zeroLine,
            tickfont: { color: tc.muted },
          },
          yaxis: {
            title: {
              text: 'Measurement Date',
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
