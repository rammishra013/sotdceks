import { create } from 'zustand'

export type ThemeMode = 'light' | 'dark'

const THEME_STORAGE_KEY = 'nexora-theme'
const DEFAULT_THEME: ThemeMode = 'light'

const getInitialTheme = (): ThemeMode => {
  if (typeof window === 'undefined') return DEFAULT_THEME
  // If no stored preference, default to light
  const storedTheme = window.localStorage.getItem(THEME_STORAGE_KEY)
  if (storedTheme === 'light' || storedTheme === 'dark') {
    return storedTheme
  }
  // Persist the default so it's explicit
  window.localStorage.setItem(THEME_STORAGE_KEY, DEFAULT_THEME)
  return DEFAULT_THEME
}

const persistTheme = (theme: ThemeMode) => {
  if (typeof window === 'undefined') return
  window.localStorage.setItem(THEME_STORAGE_KEY, theme)
}

interface UiState {
  sidebarOpen: boolean
  unitHz: boolean // true = Hz, false = CPM
  theme: ThemeMode
  toggleSidebar: () => void
  toggleUnit: () => void
  setUnitHz: (hz: boolean) => void
  setTheme: (mode: ThemeMode) => void
  toggleTheme: () => void
}

export const useUiStore = create<UiState>((set) => ({
  sidebarOpen: true,
  unitHz: true,
  theme: getInitialTheme(),
  toggleSidebar: () => set((s) => ({ sidebarOpen: !s.sidebarOpen })),
  toggleUnit: () => set((s) => ({ unitHz: !s.unitHz })),
  setUnitHz: (hz) => set(() => ({ unitHz: hz })),
  setTheme: (mode) => {
    persistTheme(mode)
    set(() => ({ theme: mode }))
  },
  toggleTheme: () =>
    set((state) => {
      const nextTheme: ThemeMode = state.theme === 'dark' ? 'light' : 'dark'
      persistTheme(nextTheme)
      return { theme: nextTheme }
    }),
}))
