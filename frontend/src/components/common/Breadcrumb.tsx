import { Link, useLocation } from 'react-router-dom'
import { ChevronRight, Home } from 'lucide-react'

const routeLabels: Record<string, string> = {
  '': 'Dashboard',
  equipment: 'Equipment',
  'data-management': 'Data Management',
  upload: 'Upload',
  analysis: 'Analysis',
  new: 'New Analysis',
  history: 'History',
  compare: 'Compare',
  plots: 'Plots',
  'time-fft': 'Time & FFT',
  spectrogram: 'Spectrogram',
  waterfall: 'Waterfall',
  kurtogram: 'Kurtogram',
  reports: 'Reports',
  'ai-agent': 'AI Agent',
  profile: 'Profile',
  settings: 'Settings',
  notifications: 'Notifications',
  admin: 'Admin',
  'audit-log': 'Audit Log',
  users: 'User Management',
}

export default function Breadcrumb() {
  const location = useLocation()
  const segments = location.pathname.split('/').filter(Boolean)

  if (segments.length === 0) return null

  const crumbs = segments.map((seg, i) => {
    const path = '/' + segments.slice(0, i + 1).join('/')
    const isUuid = /^[0-9a-f]{8}-[0-9a-f]{4}/.test(seg)
    const label = isUuid ? 'Details' : (routeLabels[seg] || seg)
    const isLast = i === segments.length - 1
    return { path, label, isLast }
  })

  return (
    <nav className="flex items-center gap-1.5 text-xs text-v-muted mb-4">
      <Link
        to="/"
        className="hover:text-v-text transition-colors flex items-center gap-1"
      >
        <Home size={12} />
        <span>Home</span>
      </Link>
      {crumbs.map((crumb) => (
        <span key={crumb.path} className="flex items-center gap-1.5">
          <ChevronRight size={12} className="text-v-grid" />
          {crumb.isLast ? (
            <span className="text-v-text font-medium">{crumb.label}</span>
          ) : (
            <Link to={crumb.path} className="hover:text-v-text transition-colors">
              {crumb.label}
            </Link>
          )}
        </span>
      ))}
    </nav>
  )
}
