import { useEffect } from 'react'
import { Outlet } from 'react-router-dom'
import { useUiStore } from '@/stores/uiStore'
import Footer from './Footer'

export default function AuthLayout() {
  const { theme, setTheme } = useUiStore()

  // Force light theme on auth pages, restore user preference on unmount
  useEffect(() => {
    const previous = theme
    if (previous !== 'light') {
      setTheme('light')
    }
    return () => {
      const stored = window.localStorage.getItem('nexora-theme')
      if (stored === 'dark') {
        setTheme('dark')
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  return (
    <div className="min-h-screen bg-v-bg flex flex-col">
      <div className="flex-1 flex items-center justify-center px-4 py-8">
        <div className="w-full max-w-md">
          {/* Software name — gradient wordmark */}
          <div className="flex flex-col items-center mb-8 gap-5">
            <div className="flex flex-col items-center gap-1">
              <div className="flex items-center gap-4">
                <div className="w-14 h-px" style={{ background: 'linear-gradient(to right, transparent, rgba(153,48,210,0.45))' }} />
                <h1
                  className="text-3xl font-bold tracking-[0.22em] uppercase"
                  style={{
                    background: 'linear-gradient(to right, #9930d2 0%, #3c5daa 55%, #2bc3ea 100%)',
                    WebkitBackgroundClip: 'text',
                    WebkitTextFillColor: 'transparent',
                    backgroundClip: 'text',
                  }}
                >
                  NEXORA
                </h1>
                <div className="w-14 h-px" style={{ background: 'linear-gradient(to left, transparent, rgba(43,195,234,0.45))' }} />
              </div>
              <p className="text-[10px] tracking-widest uppercase text-v-muted/50">
                Intelligent Condition Monitoring
              </p>
            </div>

            {/* Company logo — Powered by */}
            <div className="flex flex-col items-center gap-2">
              <p className="text-[9px] uppercase tracking-[0.2em] text-v-muted/40">Powered by</p>
              <img src="/logo.png" alt="OpEx360AI" className="h-10 w-auto object-contain" />
            </div>
          </div>

          {/* Auth form card */}
          <div className="card" style={{ boxShadow: '0 4px 24px rgba(0,0,0,0.08)' }}>
            <Outlet />
          </div>
        </div>
      </div>
      <Footer />
    </div>
  )
}
