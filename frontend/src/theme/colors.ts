export const COLORS = {
  bg_main: '#14162a',
  panel: '#1a1e38',
  grid: '#34495e',
  text: '#ffffff',
  muted: '#a0aec0',
  blue: '#54a0ff',
  purple: '#9b59b6',
  orange: '#f39c12',
  red: '#e74c3c',
  green: '#2ecc71',
} as const

export const PLOTLY_LAYOUT = {
  paper_bgcolor: 'rgba(0,0,0,0)',
  plot_bgcolor: 'rgba(0,0,0,0)',
  font: { color: COLORS.text },
  margin: { l: 60, r: 30, t: 60, b: 60 },
  xaxis: {
    gridcolor: COLORS.grid,
    zerolinecolor: COLORS.grid,
    tickfont: { color: COLORS.muted },
  },
  yaxis: {
    gridcolor: COLORS.grid,
    zerolinecolor: COLORS.grid,
    tickfont: { color: COLORS.muted },
  },
} as const
