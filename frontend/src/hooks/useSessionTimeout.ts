import { useEffect, useRef, useCallback } from 'react'
import { useAuthStore } from '@/stores/authStore'

const SESSION_TIMEOUT_MS = 30 * 60 * 1000 // 30 minutes of inactivity
const ACTIVITY_EVENTS = ['mousedown', 'keydown', 'scroll', 'touchstart'] as const

export function useSessionTimeout() {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated)
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  const resetTimer = useCallback(() => {
    if (timerRef.current) clearTimeout(timerRef.current)
    timerRef.current = setTimeout(() => {
      if (useAuthStore.getState().isAuthenticated) {
        useAuthStore.getState().logout()
        window.location.href = '/login?reason=timeout'
      }
    }, SESSION_TIMEOUT_MS)
  }, [])

  useEffect(() => {
    if (!isAuthenticated) return

    resetTimer()

    for (const event of ACTIVITY_EVENTS) {
      window.addEventListener(event, resetTimer, { passive: true })
    }

    return () => {
      if (timerRef.current) clearTimeout(timerRef.current)
      for (const event of ACTIVITY_EVENTS) {
        window.removeEventListener(event, resetTimer)
      }
    }
  }, [isAuthenticated, resetTimer])
}
