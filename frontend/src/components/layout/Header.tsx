import { useState, useRef, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import {
  Menu,
  ChevronDown,
  LogOut,
  User,
  Settings,
  Moon,
  SunMedium,
  Search,
  X,
  Loader2,
  Database,
  FlaskConical,
  FileText,
} from 'lucide-react'
import { useUiStore } from '@/stores/uiStore'
import { useAuthStore } from '@/stores/authStore'
import { authApi } from '@/services/authApi'
import api from '@/services/api'
import toast from 'react-hot-toast'

interface SearchResults {
  equipment: { id: string; name: string; asset_type: string; code: string | null }[]
  analyses: { id: string; asset_name: string | null; analysis_type: string | null; status: string; created_at: string | null }[]
  reports: { id: string; asset_name: string | null; format: string | null; status: string; created_at: string | null }[]
}

export default function Header() {
  const { toggleSidebar, theme, toggleTheme } = useUiStore()
  const { user, logout } = useAuthStore()
  const navigate = useNavigate()
  const [menuOpen, setMenuOpen] = useState(false)
  const [searchOpen, setSearchOpen] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')
  const menuRef = useRef<HTMLDivElement>(null)
  const searchRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (menuRef.current && !menuRef.current.contains(event.target as Node)) {
        setMenuOpen(false)
      }
      if (searchRef.current && !searchRef.current.contains(event.target as Node)) {
        setSearchOpen(false)
      }
    }
    document.addEventListener('mousedown', handleClickOutside)
    return () => document.removeEventListener('mousedown', handleClickOutside)
  }, [])

  useEffect(() => {
    function handleKeyDown(e: KeyboardEvent) {
      if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
        e.preventDefault()
        setSearchOpen(true)
      }
      if (e.key === 'Escape') {
        setSearchOpen(false)
      }
    }
    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [])

  // Global search
  const { data: searchResults, isLoading: searchLoading } = useQuery({
    queryKey: ['global-search', searchQuery],
    queryFn: () => api.get<SearchResults>(`/search?q=${encodeURIComponent(searchQuery)}`).then((r) => r.data),
    enabled: searchQuery.length >= 2,
    staleTime: 10000,
  })

  const totalResults = searchResults
    ? searchResults.equipment.length + searchResults.analyses.length + searchResults.reports.length
    : 0

  const handleLogout = async () => {
    try {
      await authApi.logout()
    } catch {
      // Proceed with local logout even if API call fails
    }
    logout()
    navigate('/login')
    toast.success('Logged out successfully')
  }

  const goTo = (path: string) => {
    navigate(path)
    setSearchOpen(false)
    setSearchQuery('')
  }

  const initials = user?.full_name
    ?.split(' ')
    .map((n) => n[0])
    .join('')
    .toUpperCase()
    .slice(0, 2) || 'U'

  return (
    <header className="h-14 bg-v-panel border-b border-v-grid/30 flex items-center px-6 sticky top-0 z-20 gap-4">
      {/* Left side */}
      <div className="flex items-center gap-3 flex-shrink-0">
        <button
          onClick={toggleSidebar}
          className="p-2 rounded-lg text-v-muted hover:text-v-text hover:bg-v-grid/20 transition-colors"
        >
          <Menu size={18} />
        </button>

        {/* Search */}
        <div className="relative" ref={searchRef}>
          <button
            onClick={() => setSearchOpen(true)}
            className="flex items-center gap-2 px-3 py-1.5 rounded-lg border border-v-grid/40 text-v-muted hover:border-v-grid hover:text-v-text transition-colors text-sm"
          >
            <Search size={14} />
            <span className="hidden sm:inline">Search...</span>
            <kbd className="hidden md:inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded bg-v-grid/30 text-[10px] font-medium text-v-muted">
              ⌘K
            </kbd>
          </button>

          {searchOpen && (
            <div
              className="absolute left-0 top-full mt-2 w-96 bg-v-panel border border-v-grid/40 rounded-xl overflow-hidden z-50"
              style={{ boxShadow: '0 8px 32px rgba(0,0,0,0.15)' }}
            >
              <div className="flex items-center gap-2 px-3 py-2 border-b border-v-grid/30">
                <Search size={14} className="text-v-muted flex-shrink-0" />
                <input
                  autoFocus
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search equipment, analyses, reports..."
                  className="flex-1 bg-transparent text-sm text-v-text placeholder-v-muted/50 outline-none"
                />
                {searchQuery && (
                  <button onClick={() => setSearchQuery('')} className="text-v-muted hover:text-v-text">
                    <X size={14} />
                  </button>
                )}
              </div>

              <div className="max-h-80 overflow-y-auto">
                {searchLoading && (
                  <div className="flex items-center justify-center py-6">
                    <Loader2 size={16} className="text-v-blue animate-spin" />
                  </div>
                )}

                {searchQuery.length >= 2 && !searchLoading && totalResults === 0 && (
                  <div className="py-6 text-center text-sm text-v-muted">No results found</div>
                )}

                {searchResults && totalResults > 0 && (
                  <div className="py-1">
                    {searchResults.equipment.length > 0 && (
                      <div>
                        <div className="px-3 py-1.5 text-[10px] font-semibold uppercase tracking-wider text-v-muted">Equipment</div>
                        {searchResults.equipment.map((item) => (
                          <button key={item.id} onClick={() => goTo('/equipment')} className="flex items-center gap-3 w-full px-3 py-2 text-left hover:bg-v-grid/20 transition-colors">
                            <Database size={14} className="text-v-blue flex-shrink-0" />
                            <div className="flex-1 min-w-0">
                              <p className="text-sm text-v-text font-medium truncate">{item.name}</p>
                              <p className="text-xs text-v-muted">{item.asset_type}{item.code && ` — ${item.code}`}</p>
                            </div>
                          </button>
                        ))}
                      </div>
                    )}

                    {searchResults.analyses.length > 0 && (
                      <div>
                        <div className="px-3 py-1.5 text-[10px] font-semibold uppercase tracking-wider text-v-muted">Analyses</div>
                        {searchResults.analyses.map((item) => (
                          <button key={item.id} onClick={() => goTo(`/analysis/${item.id}`)} className="flex items-center gap-3 w-full px-3 py-2 text-left hover:bg-v-grid/20 transition-colors">
                            <FlaskConical size={14} className="text-v-green flex-shrink-0" />
                            <div className="flex-1 min-w-0">
                              <p className="text-sm text-v-text font-medium truncate">{item.asset_name || 'Analysis'} — {item.status}</p>
                              <p className="text-xs text-v-muted">{item.analysis_type || 'bearing_fault'}{item.created_at && ` — ${new Date(item.created_at).toLocaleDateString()}`}</p>
                            </div>
                          </button>
                        ))}
                      </div>
                    )}

                    {searchResults.reports.length > 0 && (
                      <div>
                        <div className="px-3 py-1.5 text-[10px] font-semibold uppercase tracking-wider text-v-muted">Reports</div>
                        {searchResults.reports.map((item) => (
                          <button key={item.id} onClick={() => goTo('/reports')} className="flex items-center gap-3 w-full px-3 py-2 text-left hover:bg-v-grid/20 transition-colors">
                            <FileText size={14} className="text-v-orange flex-shrink-0" />
                            <div className="flex-1 min-w-0">
                              <p className="text-sm text-v-text font-medium truncate">{item.asset_name || 'Report'} — {item.format?.toUpperCase()}</p>
                              <p className="text-xs text-v-muted">{item.status}{item.created_at && ` — ${new Date(item.created_at).toLocaleDateString()}`}</p>
                            </div>
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                )}

                {searchQuery.length < 2 && (
                  <div className="py-6 text-center text-xs text-v-muted">Type at least 2 characters to search</div>
                )}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Center — gradient wordmark */}
      <div className="flex-1 flex items-center justify-center pointer-events-none select-none">
        <div className="flex items-center gap-3">
          <div className="w-10 h-px" style={{ background: 'linear-gradient(to right, transparent, rgba(153,48,210,0.4))' }} />
          <span
            className="text-[13px] font-bold tracking-[0.18em] uppercase"
            style={{
              background: 'linear-gradient(to right, #9930d2 0%, #3c5daa 55%, #2bc3ea 100%)',
              WebkitBackgroundClip: 'text',
              WebkitTextFillColor: 'transparent',
              backgroundClip: 'text',
            }}
          >
            NEXORA
          </span>
          <div className="w-10 h-px" style={{ background: 'linear-gradient(to left, transparent, rgba(43,195,234,0.4))' }} />
        </div>
      </div>

      {/* Right side */}
      <div className="flex items-center gap-1">
        <button
          onClick={toggleTheme}
          aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}
          className="p-2 rounded-lg text-v-muted hover:text-v-text hover:bg-v-grid/20 transition-colors"
        >
          {theme === 'dark' ? <SunMedium size={18} /> : <Moon size={18} />}
        </button>

        <div className="w-px h-6 bg-v-grid/40 mx-2" />

        <div className="relative" ref={menuRef}>
          <button
            onClick={() => setMenuOpen(!menuOpen)}
            className="flex items-center gap-2 px-2 py-1 rounded-lg hover:bg-v-grid/20 transition-colors"
          >
            <div className="w-7 h-7 rounded-full bg-gradient-to-br from-v-blue to-v-purple flex items-center justify-center">
              <span className="text-xs font-semibold text-white leading-none">{initials}</span>
            </div>
            <span className="text-sm text-v-text hidden sm:block font-medium">{user?.full_name || 'User'}</span>
            <ChevronDown size={12} className={`text-v-muted transition-transform ${menuOpen ? 'rotate-180' : ''}`} />
          </button>

          {menuOpen && (
            <div
              className="absolute right-0 top-full mt-1.5 w-56 bg-v-panel border border-v-grid/40 rounded-xl py-1 z-50"
              style={{ boxShadow: '0 4px 24px rgba(0,0,0,0.12), 0 1px 4px rgba(0,0,0,0.08)' }}
            >
              <div className="px-4 py-3 border-b border-v-grid/30">
                <p className="text-sm font-medium text-v-text">{user?.full_name}</p>
                <p className="text-xs text-v-muted mt-0.5">{user?.email}</p>
              </div>
              <div className="py-1">
                <button onClick={() => { setMenuOpen(false); navigate('/profile') }} className="flex items-center gap-3 w-full px-4 py-2 text-sm text-v-muted hover:text-v-text hover:bg-v-grid/20 transition-colors">
                  <User size={15} /> Profile
                </button>
                <button onClick={() => { setMenuOpen(false); navigate('/settings') }} className="flex items-center gap-3 w-full px-4 py-2 text-sm text-v-muted hover:text-v-text hover:bg-v-grid/20 transition-colors">
                  <Settings size={15} /> Settings
                </button>
              </div>
              <div className="border-t border-v-grid/30 py-1">
                <button onClick={handleLogout} className="flex items-center gap-3 w-full px-4 py-2 text-sm text-v-red hover:bg-v-red/10 transition-colors">
                  <LogOut size={15} /> Log out
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </header>
  )
}
