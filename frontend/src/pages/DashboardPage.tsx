import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { equipmentApi } from '../services/equipmentApi'
import { dataApi } from '../services/dataApi'
import { analysisApi } from '../services/analysisApi'
import { notificationApi } from '../services/notificationApi'
import {
  Activity,
  CheckCircle,
  XCircle,
  ArrowRight,
  Clock,
  Upload,
  Search,
  Database,
  BarChart3,
  Bell,
  Loader2,
  TrendingUp,
  FileText,
  Settings2,
  Eye,
  EyeOff,
} from 'lucide-react'
import type { AnalysisSession } from '../types/analysis'

const WIDGET_STORAGE_KEY = 'nexora-dashboard-widgets'

type WidgetKey = 'summary' | 'analyses' | 'freshness' | 'uploads' | 'actions'

const WIDGET_LABELS: Record<WidgetKey, string> = {
  summary: 'Summary Cards',
  analyses: 'Recent Analyses',
  freshness: 'Data Freshness',
  uploads: 'Recent Uploads',
  actions: 'Quick Actions',
}

const DEFAULT_VISIBLE: Record<WidgetKey, boolean> = {
  summary: true,
  analyses: true,
  freshness: true,
  uploads: true,
  actions: true,
}

function loadWidgetPrefs(): Record<WidgetKey, boolean> {
  try {
    const raw = localStorage.getItem(WIDGET_STORAGE_KEY)
    if (raw) return { ...DEFAULT_VISIBLE, ...JSON.parse(raw) }
  } catch { /* ignore */ }
  return { ...DEFAULT_VISIBLE }
}

function saveWidgetPrefs(prefs: Record<WidgetKey, boolean>) {
  localStorage.setItem(WIDGET_STORAGE_KEY, JSON.stringify(prefs))
}

function timeAgo(dateStr: string | null) {
  if (!dateStr) return 'Never'
  const diff = Date.now() - new Date(dateStr).getTime()
  const mins = Math.floor(diff / 60000)
  if (mins < 1) return 'Just now'
  if (mins < 60) return `${mins}m ago`
  const hours = Math.floor(mins / 60)
  if (hours < 24) return `${hours}h ago`
  const days = Math.floor(hours / 24)
  return `${days}d ago`
}

function formatDate(dateStr: string | null): string {
  if (!dateStr) return '-'
  return new Date(dateStr).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

const statusConfig: Record<string, { label: string; color: string; icon: React.ReactNode }> = {
  complete: {
    label: 'Complete',
    color: 'bg-v-green/20 text-v-green',
    icon: <CheckCircle className="w-3.5 h-3.5" />,
  },
  running: {
    label: 'Running',
    color: 'bg-v-blue/20 text-v-blue',
    icon: <Loader2 className="w-3.5 h-3.5 animate-spin" />,
  },
  failed: {
    label: 'Failed',
    color: 'bg-v-red/20 text-v-red',
    icon: <XCircle className="w-3.5 h-3.5" />,
  },
  pending: {
    label: 'Pending',
    color: 'bg-v-muted/20 text-v-muted',
    icon: <Clock className="w-3.5 h-3.5" />,
  },
}

export default function DashboardPage() {
  const navigate = useNavigate()
  const [widgets, setWidgets] = useState<Record<WidgetKey, boolean>>(loadWidgetPrefs)
  const [customizing, setCustomizing] = useState(false)

  const toggleWidget = (key: WidgetKey) => {
    const next = { ...widgets, [key]: !widgets[key] }
    setWidgets(next)
    saveWidgetPrefs(next)
  }

  const { data: equipSummary } = useQuery({
    queryKey: ['equipment', 'summary'],
    queryFn: () => equipmentApi.summary().then((r) => r.data),
    staleTime: 30000,
  })

  const { data: dataOverview } = useQuery({
    queryKey: ['data-overview'],
    queryFn: () => dataApi.overview().then((r) => r.data),
    staleTime: 30000,
  })

  const { data: recentLogs } = useQuery({
    queryKey: ['ingestion-logs'],
    queryFn: () => dataApi.logs(5).then((r) => r.data),
    staleTime: 30000,
  })

  const { data: recentAnalyses } = useQuery({
    queryKey: ['analysis', 'history', 'dashboard'],
    queryFn: () => analysisApi.history({ limit: 5 }).then((r: { data: AnalysisSession[] }) => r.data),
    staleTime: 30000,
  })

  const { data: unreadNotifs } = useQuery({
    queryKey: ['notifications', 'unread-count'],
    queryFn: () => notificationApi.unreadCount().then((r) => r.data),
    staleTime: 15000,
  })

  const summaryCards = [
    { label: 'Equipment', value: equipSummary?.total_machines ?? '—', icon: <Activity size={22} className="text-v-blue" />, bg: 'bg-v-blue/10' },
    { label: 'Drive Ends', value: equipSummary?.total_drive_ends ?? '—', icon: <CheckCircle size={22} className="text-v-green" />, bg: 'bg-v-green/10' },
    { label: 'Data Batches', value: dataOverview?.total_batches ?? '—', icon: <Database size={22} className="text-v-purple" />, bg: 'bg-v-purple/10' },
    { label: 'Data Points', value: (dataOverview?.total_overall_measurements ?? 0) + (dataOverview?.total_spectra_measurements ?? 0), icon: <BarChart3 size={22} className="text-v-orange" />, bg: 'bg-v-orange/10' },
  ]

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-v-text">Dashboard</h1>
          <p className="text-sm text-v-muted mt-1">Overview of your vibration monitoring system</p>
        </div>
        <div className="flex items-center gap-2">
          {(unreadNotifs?.count ?? 0) > 0 && (
            <button onClick={() => navigate('/notifications')} className="btn-secondary text-sm flex items-center gap-2">
              <Bell size={14} /> {unreadNotifs!.count} unread
            </button>
          )}
          <div className="relative">
            <button
              onClick={() => setCustomizing(!customizing)}
              className={`p-2 rounded-lg transition-colors ${customizing ? 'bg-v-blue/10 text-v-blue' : 'text-v-muted hover:text-v-text hover:bg-v-grid/20'}`}
              title="Customize dashboard"
            >
              <Settings2 size={18} />
            </button>
            {customizing && (
              <div className="absolute right-0 top-full mt-2 w-56 bg-v-panel border border-v-grid/40 rounded-xl py-2 z-30"
                style={{ boxShadow: '0 4px 24px rgba(0,0,0,0.12)' }}
              >
                <div className="px-3 pb-2 border-b border-v-grid/30">
                  <p className="text-xs font-semibold text-v-text">Toggle Widgets</p>
                </div>
                {(Object.keys(WIDGET_LABELS) as WidgetKey[]).map((key) => (
                  <button
                    key={key}
                    onClick={() => toggleWidget(key)}
                    className="flex items-center gap-2 w-full px-3 py-1.5 text-sm hover:bg-v-grid/20 transition-colors"
                  >
                    {widgets[key] ? (
                      <Eye size={14} className="text-v-blue" />
                    ) : (
                      <EyeOff size={14} className="text-v-muted" />
                    )}
                    <span className={widgets[key] ? 'text-v-text' : 'text-v-muted'}>{WIDGET_LABELS[key]}</span>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Summary Cards */}
      {widgets.summary && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {summaryCards.map((card) => (
            <div key={card.label} className="card flex items-center gap-4">
              <div className={`w-12 h-12 rounded-xl ${card.bg} flex items-center justify-center flex-shrink-0`}>
                {card.icon}
              </div>
              <div>
                <p className="text-2xl font-bold text-v-text">{card.value}</p>
                <p className="text-sm text-v-muted">{card.label}</p>
              </div>
            </div>
          ))}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Recent Analyses */}
        {widgets.analyses && (
          <div className="lg:col-span-2 card">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-semibold text-v-text">Recent Analyses</h2>
              <button onClick={() => navigate('/analysis/history')} className="text-sm text-v-blue hover:underline flex items-center gap-1">
                View all <ArrowRight size={14} />
              </button>
            </div>
            {recentAnalyses && recentAnalyses.length > 0 ? (
              <div className="space-y-2">
                {recentAnalyses.map((session: AnalysisSession) => {
                  const status = statusConfig[session.status] || statusConfig.pending
                  return (
                    <div
                      key={session.id}
                      onClick={() => navigate(`/analysis/${session.id}`)}
                      className="flex items-center gap-3 py-2.5 px-3 rounded-lg hover:bg-v-grid/10 cursor-pointer transition-colors"
                    >
                      <div className={`w-8 h-8 rounded-lg flex items-center justify-center ${
                        session.status === 'complete' ? 'bg-v-green/10' : session.status === 'failed' ? 'bg-v-red/10' : session.status === 'running' ? 'bg-v-blue/10' : 'bg-v-muted/10'
                      }`}>
                        {status.icon}
                      </div>
                      <div className="flex-1 min-w-0">
                        <p className="text-sm text-v-text font-medium truncate">{session.analysis_type ?? 'Bearing'} Analysis</p>
                        <p className="text-xs text-v-muted">{formatDate(session.created_at)}</p>
                      </div>
                      <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium ${status.color}`}>
                        {status.label}
                      </span>
                    </div>
                  )
                })}
              </div>
            ) : (
              <div className="text-center py-12">
                <TrendingUp className="w-10 h-10 text-v-muted mx-auto mb-3" />
                <p className="text-v-muted text-sm">No analyses yet. Run your first analysis.</p>
              </div>
            )}
          </div>
        )}

        {/* Sidebar panel */}
        <div className="space-y-6">
          {/* Data Freshness */}
          {widgets.freshness && (
            <div className="card">
              <h2 className="text-lg font-semibold text-v-text mb-4">Data Freshness</h2>
              <div className="space-y-3">
                <div className="flex items-center gap-3 text-v-muted">
                  <Clock size={18} />
                  <div>
                    <p className="text-sm text-v-text">Last upload: {timeAgo(dataOverview?.latest_ingestion ?? null)}</p>
                    <p className="text-xs text-v-muted/70">{dataOverview?.total_batches ?? 0} batches total</p>
                  </div>
                </div>
                <div className="flex items-center gap-3 text-v-muted">
                  <Database size={18} />
                  <div>
                    <p className="text-sm text-v-text">{dataOverview?.total_waveforms ?? 0} waveforms stored</p>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Recent Uploads */}
          {widgets.uploads && (
            <div className="card">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-lg font-semibold text-v-text">Recent Uploads</h2>
                <button onClick={() => navigate('/data-management')} className="text-xs text-v-blue hover:underline">All</button>
              </div>
              {recentLogs && recentLogs.length > 0 ? (
                <div className="space-y-2">
                  {recentLogs.slice(0, 3).map((log) => (
                    <div key={log.id} className="flex items-center gap-3 py-1.5">
                      <div className={`w-6 h-6 rounded flex items-center justify-center ${
                        log.status === 'success' ? 'bg-v-green/10' : log.status === 'failed' ? 'bg-v-red/10' : 'bg-v-orange/10'
                      }`}>
                        {log.status === 'success' ? <CheckCircle size={12} className="text-v-green" /> : log.status === 'failed' ? <XCircle size={12} className="text-v-red" /> : <Clock size={12} className="text-v-orange" />}
                      </div>
                      <div className="flex-1 min-w-0">
                        <p className="text-xs text-v-text truncate">{log.original_filename || 'Unknown'}</p>
                        <p className="text-[10px] text-v-muted">{log.rows_inserted ?? 0} rows</p>
                      </div>
                      <span className="text-[10px] text-v-muted">{timeAgo(log.started_at)}</span>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-v-muted text-xs text-center py-4">No uploads yet</p>
              )}
            </div>
          )}

          {/* Quick Actions */}
          {widgets.actions && (
            <div className="card">
              <h2 className="text-lg font-semibold text-v-text mb-4">Quick Actions</h2>
              <div className="space-y-2">
                <button onClick={() => navigate('/analysis/new')} className="btn-primary w-full text-sm flex items-center justify-center gap-2">
                  <Activity size={14} /> New Analysis
                </button>
                <button onClick={() => navigate('/data-management/upload')} className="btn-secondary w-full text-sm flex items-center justify-center gap-2">
                  <Upload size={14} /> Upload Data
                </button>
                <button onClick={() => navigate('/reports')} className="btn-secondary w-full text-sm flex items-center justify-center gap-2">
                  <FileText size={14} /> Reports
                </button>
                <button onClick={() => navigate('/equipment')} className="btn-secondary w-full text-sm flex items-center justify-center gap-2">
                  <Search size={14} /> Equipment
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
