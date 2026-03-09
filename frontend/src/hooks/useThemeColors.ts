import { useMemo } from 'react'
import { useUiStore } from '@/stores/uiStore'

/**
 * Converts space-separated RGB string "R G B" to hex "#rrggbb".
 * Falls back to the raw value if it can't be parsed.
 */
function rgbToHex(rgb: string): string {
  const parts = rgb.trim().split(/\s+/).map(Number)
  if (parts.length === 3 && parts.every((n) => !isNaN(n))) {
    return (
      '#' +
      parts.map((n) => Math.max(0, Math.min(255, n)).toString(16).padStart(2, '0')).join('')
    )
  }
  return rgb // fallback
}

/**
 * Returns the resolved hex values of our CSS-variable tokens.
 * CSS vars are stored as space-separated RGB (e.g. "245 245 245").
 * Re-computes whenever the Zustand theme flips, so Plotly layouts
 * get the right colours for light / dark mode.
 */
export function useThemeColors() {
  const theme = useUiStore((s) => s.theme)

  return useMemo(() => {
    const style = getComputedStyle(document.documentElement)
    const get = (v: string) => rgbToHex(style.getPropertyValue(v).trim())

    return {
      bg: get('--v-bg'),
      panel: get('--v-panel'),
      grid: get('--v-grid'),
      text: get('--v-text'),
      muted: get('--v-muted'),
      blue: get('--v-blue'),
      purple: get('--v-purple'),
      orange: get('--v-orange'),
      red: get('--v-red'),
      green: get('--v-green'),
      yellow: get('--v-yellow'),
      // Plotly-specific helpers
      plotBg: get('--v-panel'),
      paperBg: get('--v-bg'),
      gridLine: theme === 'dark' ? 'rgba(255,255,255,0.06)' : 'rgba(0,0,0,0.08)',
      zeroLine: theme === 'dark' ? 'rgba(255,255,255,0.1)' : 'rgba(0,0,0,0.12)',
      annotationBg: theme === 'dark' ? 'rgba(20,22,42,0.8)' : 'rgba(255,255,255,0.9)',
      theme,
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [theme])
}
