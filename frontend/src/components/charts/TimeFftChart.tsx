import Plot from 'react-plotly.js'
import { useThemeColors } from '@/hooks/useThemeColors'

interface TimeFftChartProps {
  timeData: number[]
  fftFrequencies: number[]
  fftAmplitudes: number[]
  samplingRate: number
  unit: string
  dataType: string
}

export default function TimeFftChart({
  timeData,
  fftFrequencies,
  fftAmplitudes,
  samplingRate,
  unit,
  dataType,
}: TimeFftChartProps) {
  const tc = useThemeColors()
  const timeAxis = timeData.map((_, i) => i / samplingRate)

  const labelMap: Record<string, string> = {
    velocity: 'Velocity',
    acceleration: 'Acceleration',
    envelope: 'Envelope',
  }
  const displayType = labelMap[dataType] || dataType

  return (
    <div className="w-full">
      <Plot
        data={[
          {
            x: timeAxis,
            y: timeData,
            type: 'scatter',
            mode: 'lines',
            line: { color: tc.blue, width: 1 },
            name: 'Time Waveform',
            xaxis: 'x1',
            yaxis: 'y1',
          },
          {
            x: fftFrequencies,
            y: fftAmplitudes,
            type: 'scatter',
            mode: 'lines',
            line: { color: tc.blue, width: 1 },
            name: 'FFT',
            xaxis: 'x2',
            yaxis: 'y2',
          },
        ]}
        layout={{
          autosize: true,
          height: 600,
          paper_bgcolor: tc.paperBg,
          plot_bgcolor: tc.plotBg,
          font: { color: tc.muted, size: 12 },
          margin: { l: 60, r: 30, t: 40, b: 50 },
          showlegend: false,
          grid: {
            rows: 2,
            columns: 1,
            subplots: ['xy', 'x2y2'],
            roworder: 'top to bottom' as const,
          },
          xaxis: {
            title: { text: 'Time (s)', font: { color: tc.muted, size: 11 } },
            gridcolor: tc.gridLine,
            zerolinecolor: tc.zeroLine,
            tickfont: { color: tc.muted },
            domain: [0, 1],
          },
          yaxis: {
            title: {
              text: displayType + ' (' + unit + ')',
              font: { color: tc.muted, size: 11 },
            },
            gridcolor: tc.gridLine,
            zerolinecolor: tc.zeroLine,
            tickfont: { color: tc.muted },
            domain: [0.55, 1],
          },
          xaxis2: {
            title: {
              text: 'Frequency (Hz)',
              font: { color: tc.muted, size: 11 },
            },
            gridcolor: tc.gridLine,
            zerolinecolor: tc.zeroLine,
            tickfont: { color: tc.muted },
            domain: [0, 1],
            anchor: 'y2',
          },
          yaxis2: {
            title: {
              text: 'Amplitude (' + unit + ')',
              font: { color: tc.muted, size: 11 },
            },
            gridcolor: tc.gridLine,
            zerolinecolor: tc.zeroLine,
            tickfont: { color: tc.muted },
            domain: [0, 0.4],
            anchor: 'x2',
          },
          annotations: [
            {
              text: '<b>Time Waveform</b>',
              xref: 'paper',
              yref: 'paper',
              x: 0,
              y: 1.02,
              showarrow: false,
              font: { color: tc.text, size: 13 },
            },
            {
              text: '<b>FFT Spectrum</b>',
              xref: 'paper',
              yref: 'paper',
              x: 0,
              y: 0.43,
              showarrow: false,
              font: { color: tc.text, size: 13 },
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
