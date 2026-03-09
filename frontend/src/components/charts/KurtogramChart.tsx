import Plot from 'react-plotly.js'
import { useThemeColors } from '@/hooks/useThemeColors'

interface KurtogramChartProps {
  frequencies: number[]
  bandwidthLabels: string[]
  kurtosisMatrix: number[][]  // [bandwidth_idx][freq_idx]
  samplingRate: number
}

export default function KurtogramChart({
  frequencies,
  bandwidthLabels,
  kurtosisMatrix,
}: KurtogramChartProps) {
  const tc = useThemeColors()

  // Find max kurtosis value and its location
  let maxVal = -Infinity
  let maxBwIdx = 0
  let maxFreqIdx = 0
  for (let bIdx = 0; bIdx < kurtosisMatrix.length; bIdx++) {
    for (let fIdx = 0; fIdx < kurtosisMatrix[bIdx].length; fIdx++) {
      if (kurtosisMatrix[bIdx][fIdx] > maxVal) {
        maxVal = kurtosisMatrix[bIdx][fIdx]
        maxBwIdx = bIdx
        maxFreqIdx = fIdx
      }
    }
  }

  const maxFreq = frequencies[maxFreqIdx]
  const maxBwLabel = bandwidthLabels[maxBwIdx]
  const markerColor = tc.theme === 'dark' ? '#ffffff' : '#000000'

  return (
    <div className="w-full">
      <Plot
        data={[
          {
            x: frequencies,
            y: bandwidthLabels,
            z: kurtosisMatrix,
            type: 'heatmap',
            colorscale: 'Hot',
            colorbar: {
              title: {
                text: 'Kurtosis',
                font: { color: tc.muted, size: 12 },
              },
              tickfont: { color: tc.muted },
            },
            hoverongaps: false,
          },
          {
            x: [maxFreq],
            y: [maxBwLabel],
            type: 'scatter',
            mode: 'markers',
            marker: {
              symbol: 'cross-thin',
              size: 14,
              color: markerColor,
              line: { color: markerColor, width: 2 },
            },
            name: 'Max Kurtosis',
            showlegend: false,
            hoverinfo: 'skip',
          },
        ]}
        layout={{
          autosize: true,
          height: 500,
          paper_bgcolor: tc.paperBg,
          plot_bgcolor: tc.plotBg,
          font: { color: tc.muted, size: 12 },
          margin: { l: 80, r: 30, t: 40, b: 50 },
          showlegend: false,
          xaxis: {
            title: { text: 'Frequency (Hz)', font: { color: tc.muted, size: 11 } },
            gridcolor: tc.gridLine,
            zerolinecolor: tc.zeroLine,
            tickfont: { color: tc.muted },
          },
          yaxis: {
            title: { text: 'Bandwidth', font: { color: tc.muted, size: 11 } },
            gridcolor: tc.gridLine,
            zerolinecolor: tc.zeroLine,
            tickfont: { color: tc.muted },
          },
          annotations: [
            {
              x: maxFreq,
              y: maxBwLabel,
              text: `Max: ${maxVal.toFixed(2)}`,
              showarrow: true,
              arrowhead: 0,
              arrowcolor: markerColor,
              font: { color: markerColor, size: 12 },
              bgcolor: tc.annotationBg,
              bordercolor: markerColor,
              borderwidth: 1,
              borderpad: 4,
              ax: 40,
              ay: -30,
            },
          ],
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
