import { useState } from 'react'
import { NavLink, useLocation } from 'react-router-dom'
import {
  LayoutDashboard,
  FlaskConical,
  BarChart3,
  FileText,
  Bot,
  Database,
  Settings2,
  ChevronDown,
  ChevronRight,
  Users,
  ScrollText,
  HelpCircle,
  UserCheck,
  Terminal,
} from 'lucide-react'
import { useAuthStore } from '@/stores/authStore'
import { useUiStore } from '@/stores/uiStore'
import clsx from 'clsx'

interface NavSection {
  label: string
  icon: React.ReactNode
  children: { label: string; path: string }[]
}

const navSections: NavSection[] = [
  {
    label: 'Analysis',
    icon: <FlaskConical size={20} />,
    children: [
      { label: 'New Analysis', path: '/analysis/new' },
      { label: 'History', path: '/analysis/history' },
      { label: 'Compare', path: '/analysis/compare' },
    ],
  },
  {
    label: 'Plots',
    icon: <BarChart3 size={20} />,
    children: [
      { label: 'Time & FFT', path: '/plots/time-fft' },
      { label: 'Spectrogram', path: '/plots/spectrogram' },
      { label: 'Waterfall', path: '/plots/waterfall' },
      { label: 'Kurtogram', path: '/plots/kurtogram' },
    ],
  },
]

const navLinks = [
  { label: 'Dashboard', icon: <LayoutDashboard size={20} />, path: '/' },
]

const bottomLinks = [
  { label: 'Equipment', icon: <Settings2 size={20} />, path: '/equipment' },
  { label: 'Data Management', icon: <Database size={20} />, path: '/data-management' },
  { label: 'Reports', icon: <FileText size={20} />, path: '/reports' },
  { label: 'AI Agent', icon: <Bot size={20} />, path: '/ai-agent' },
]

const adminLinks = [
  { label: 'User Management', icon: <Users size={20} />, path: '/admin/users' },
  { label: 'Access Requests', icon: <UserCheck size={20} />, path: '/admin/access-requests' },
  { label: 'Audit Log', icon: <ScrollText size={20} />, path: '/admin/audit-log' },
]

const developerLinks = [
  { label: 'User Management', icon: <Users size={20} />, path: '/admin/users' },
  { label: 'Access Requests', icon: <UserCheck size={20} />, path: '/admin/access-requests' },
  { label: 'Audit Log', icon: <ScrollText size={20} />, path: '/admin/audit-log' },
  { label: 'Area Access', icon: <Terminal size={20} />, path: '/developer' },
  { label: 'Knowledge Base', icon: <Bot size={20} />, path: '/ai-agent?tab=knowledge' },
]

function CollapsibleSection({ section }: { section: NavSection }) {
  const [open, setOpen] = useState(false)
  const location = useLocation()
  const isActive = section.children.some((c) => location.pathname.startsWith(c.path))

  return (
    <div>
      <button
        onClick={() => setOpen(!open)}
        className={clsx(
          'flex items-center gap-3 px-4 py-2.5 rounded-lg w-full transition-colors',
          isActive
            ? 'text-v-blue bg-v-blue/10 font-medium'
            : 'text-v-muted hover:text-v-text hover:bg-v-grid/20'
        )}
      >
        {section.icon}
        <span className="flex-1 text-left text-sm">{section.label}</span>
        {open ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
      </button>
      {open && (
        <div className="ml-4 mt-1 space-y-0.5">
          {section.children.map((child) => (
            <NavLink
              key={child.path}
              to={child.path}
              onClick={closeMobileNav}
              className={({ isActive }) =>
                isActive ? 'sidebar-link-active text-sm pl-7' : 'sidebar-link text-sm pl-7'
              }
            >
              {child.label}
            </NavLink>
          ))}
        </div>
      )}
    </div>
  )
}

function closeMobileNav() {
  if (window.innerWidth < 1024) {
    useUiStore.getState().toggleSidebar()
  }
}

export default function Sidebar() {
  const { sidebarOpen, toggleSidebar } = useUiStore()
  const { user } = useAuthStore()

  const isAdmin = user?.roles?.some((r: string) => ['admin', 'super_admin'].includes(r))
  const isDeveloper = user?.roles?.some((r: string) => r === 'developer')

  if (!sidebarOpen) return null

  return (
    <>
      {/* Mobile backdrop */}
      <div
        className="fixed inset-0 bg-black/50 z-20 lg:hidden"
        onClick={toggleSidebar}
      />
      <aside className="w-64 h-screen bg-v-panel border-r border-v-grid/30 flex flex-col fixed left-0 top-0 z-30">
      {/* Brand */}
      <div className="px-5 py-4 border-b border-v-grid/30 flex items-center justify-center">
        <img src="/logo.png" alt="NEXORA" className="h-10 w-auto object-contain max-w-[160px]" />
      </div>

      {/* Navigation */}
      <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
        {/* Top-level links */}
        {navLinks.map((link) => (
          <NavLink
            key={link.path}
            to={link.path}
            end
            onClick={closeMobileNav}
            className={({ isActive }) =>
              isActive ? 'sidebar-link-active' : 'sidebar-link'
            }
          >
            {link.icon}
            <span className="text-sm">{link.label}</span>
          </NavLink>
        ))}

        {/* Collapsible sections */}
        {navSections.map((section) => (
          <CollapsibleSection key={section.label} section={section} />
        ))}

        <div className="my-3 border-t border-v-grid/20" />

        {/* Bottom links */}
        {bottomLinks.map((link) => (
          <NavLink
            key={link.path}
            to={link.path}
            onClick={closeMobileNav}
            className={({ isActive }) =>
              isActive ? 'sidebar-link-active' : 'sidebar-link'
            }
          >
            {link.icon}
            <span className="text-sm">{link.label}</span>
          </NavLink>
        ))}

        {/* Admin section */}
        {isAdmin && (
          <>
            <div className="my-3 border-t border-v-grid/20" />
            <p className="px-4 py-1 text-[10px] font-semibold uppercase tracking-wider text-v-muted">
              Admin
            </p>
            {adminLinks.map((link) => (
              <NavLink
                key={link.path}
                to={link.path}
                onClick={closeMobileNav}
                className={({ isActive }) =>
                  isActive ? 'sidebar-link-active' : 'sidebar-link'
                }
              >
                {link.icon}
                <span className="text-sm">{link.label}</span>
              </NavLink>
            ))}
          </>
        )}

        {/* Developer section — only shown to developer role */}
        {isDeveloper && (
          <>
            <div className="my-3 border-t border-v-grid/20" />
            <p className="px-4 py-1 text-[10px] font-semibold uppercase tracking-wider text-v-muted/60">
              Developer
            </p>
            {developerLinks.map((link) => (
              <NavLink
                key={link.path}
                to={link.path}
                onClick={closeMobileNav}
                className={({ isActive }) =>
                  isActive ? 'sidebar-link-active' : 'sidebar-link'
                }
              >
                {link.icon}
                <span className="text-sm">{link.label}</span>
              </NavLink>
            ))}
          </>
        )}
      </nav>

      {/* Footer */}
      <div className="px-3 py-3 border-t border-v-grid/30 space-y-1">
        <NavLink
          to="/help"
          onClick={closeMobileNav}
          className={({ isActive }) =>
            isActive ? 'sidebar-link-active' : 'sidebar-link'
          }
        >
          <HelpCircle size={20} />
          <span className="text-sm">Help</span>
        </NavLink>
        <p className="text-[10px] text-v-muted text-center pt-1">v1.0.0</p>
      </div>
    </aside>
    </>
  )
}
