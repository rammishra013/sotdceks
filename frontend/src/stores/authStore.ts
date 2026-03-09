import { create } from 'zustand'
import { authApi } from '@/services/authApi'

interface User {
  id: string
  email: string
  full_name: string
  phone?: string
  is_active: boolean
  email_verified: boolean
  roles: string[]
}

interface AuthState {
  user: User | null
  isAuthenticated: boolean
  setUser: (user: User | null) => void
  setAuthenticated: (val: boolean) => void
  refreshUser: () => Promise<void>
  logout: () => void
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  isAuthenticated: !!sessionStorage.getItem('access_token'),
  setUser: (user) => set({ user, isAuthenticated: !!user }),
  setAuthenticated: (isAuthenticated) => set({ isAuthenticated }),
  refreshUser: async () => {
    try {
      const { data } = await authApi.getMe()
      set({ user: data, isAuthenticated: true })
    } catch {
      // Don't clear tokens here — the 401 interceptor in api.ts handles
      // real token expiration and redirects to login. Clearing here causes
      // unnecessary logouts on transient errors after profile updates.
    }
  },
  logout: () => {
    sessionStorage.removeItem('access_token')
    sessionStorage.removeItem('refresh_token')
    set({ user: null, isAuthenticated: false })
  },
}))
