import type { Config } from 'tailwindcss'

export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        'v-bg': 'rgb(var(--v-bg) / <alpha-value>)',
        'v-panel': 'rgb(var(--v-panel) / <alpha-value>)',
        'v-grid': 'rgb(var(--v-grid) / <alpha-value>)',
        'v-blue': 'rgb(var(--v-blue) / <alpha-value>)',
        'v-purple': 'rgb(var(--v-purple) / <alpha-value>)',
        'v-orange': 'rgb(var(--v-orange) / <alpha-value>)',
        'v-yellow': 'rgb(var(--v-yellow) / <alpha-value>)',
        'v-red': 'rgb(var(--v-red) / <alpha-value>)',
        'v-green': 'rgb(var(--v-green) / <alpha-value>)',
        'v-text': 'rgb(var(--v-text) / <alpha-value>)',
        'v-muted': 'rgb(var(--v-muted) / <alpha-value>)',
      },
    },
  },
  plugins: [],
} satisfies Config
