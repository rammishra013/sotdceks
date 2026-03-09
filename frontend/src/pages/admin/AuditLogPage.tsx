import { useState, useMemo } from 'react'
import { useQuery } from '@tanstack/react-query'
import {
  ScrollText,
  Loader2,
  AlertCircle,
  Filter,
  Download,
  TrendingUp,
  Users,
  Activity,
  AlertTriangle,
  Shield,
  X,
  ChevronDown,
} from 'lucide-react'
import { adminApi, type AuditLog } from '../../services/adminApi'
import { exportToCsv } from '../../utils/exportCsv'

function formatTimestamp(ts: string | null): string {
  if (!ts) return '-'
  return new Date(ts).toLocaleString('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  })
}

const actionColors: Record<string, string> = {
  login: 'bg-v-green/20 text-v-green',
  logout: 'bg-v-muted/20 text-v-muted',
  register: 'bg-v-blue/20 text-v-blue',
  analysis_run: 'bg-v-purple/20 text-v-purple',
  report_generate: 'bg-v-orange/20 text-v-orange',
  data_upload: 'bg-v-blue/20 text-v-blue',
  password_change: 'bg-v-yellow/20 text-v-yellow',
  user_deactivate: 'bg-v-red/20 text-v-red',
  user_approve: 'bg-v-green/20 text-v-green',
  user_reject: 'bg-v-red/20 text-v-red',
}

// Date range presets
const DATE_RANGES = [
  { label: 'Last 24 hours', hours: 24 },
  { label: 'Last 7 days', hours: 24 * 7 },
  { label: 'Last 30 days', hours: 24 * 30 },
  { label: 'Last 90 days', hours: 24 * 90 },
]

export default function AuditLogPage() {
  const [actionFilter, setActionFilter] = useState('')
  const [entityFilter, setEntityFilter] = useState('')
  const [page, setPage] = useState(0)
  const [selectedLog, setSelectedLog] = useState<AuditLog | null>(null)
  const [showFilters, setShowFilters] = useState(true)
  const [dateRange, setDateRange] = useState<string>('Last 24 hours')
  const [customDateFrom, setCustomDateFrom] = useState('')
  const [customDateTo, setCustomDateTo] = useState('')

  // Store computed preset date to prevent re-calculation
  const [presetDate, setPresetDate] = useState<string>(() => {
    const from = new Date()
    from.setHours(from.getHours() - 24) // Default: Last 24 hours
    return from.toISOString()
  })

  const pageSize = 25

  // Calculate date range for API calls - memoized to prevent infinite loops
  const dateParams = useMemo(() => {
    if (customDateFrom || customDateTo) {
      return {
        date_from: customDateFrom ? new Date(customDateFrom).toISOString() : undefined,
        date_to: customDateTo ? new Date(customDateTo).toISOString() : undefined,
      }
    }

    // Use pre-calculated preset date
    return {
      date_from: presetDate,
      date_to: undefined,
    }
  }, [customDateFrom, customDateTo, presetDate])

  // Fetch audit logs
  const { data, isLoading, isError } = useQuery({
    queryKey: [
      'audit-logs',
      actionFilter,
      entityFilter,
      page,
      dateParams.date_from,
      dateParams.date_to,
    ],
    queryFn: () =>
      adminApi
        .listAuditLogs({
          limit: pageSize,
          offset: page * pageSize,
          action: actionFilter || undefined,
          entity_type: entityFilter || undefined,
          ...dateParams,
        })
        .then((r) => r.data),
  })

  // Fetch statistics
  const { data: stats } = useQuery({
    queryKey: ['audit-log-stats', dateParams.date_from, dateParams.date_to],
    queryFn: () => adminApi.auditLogStats(dateParams).then((r) => r.data),
  })

  const logs = data?.logs || []
  const total = data?.total || 0
  const totalPages = Math.ceil(total / pageSize)

  const handleClearFilters = () => {
    setActionFilter('')
    setEntityFilter('')
    setCustomDateFrom('')
    setCustomDateTo('')
    setDateRange('Last 24 hours')
    setPage(0)
    // Reset preset date to last 24 hours
    const from = new Date()
    from.setHours(from.getHours() - 24)
    setPresetDate(from.toISOString())
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-v-text flex items-center gap-2">
          <ScrollText className="w-6 h-6 text-v-purple" />
          Audit Log
        </h1>
        <p className="text-sm text-v-muted mt-1">
          Track all system actions and user activity
        </p>
      </div>

      {/* Statistics Dashboard */}
      {stats && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-4">
          {/* Total Events */}
          <div className="card">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-xs font-medium text-v-muted uppercase">Total Events</p>
                <p className="text-2xl font-bold text-v-text mt-1">{stats.total_events}</p>
              </div>
              <Activity className="w-8 h-8 text-v-blue opacity-60" />
            </div>
          </div>

          {/* Unique Users */}
          <div className="card">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-xs font-medium text-v-muted uppercase">Unique Users</p>
                <p className="text-2xl font-bold text-v-text mt-1">{stats.unique_users}</p>
              </div>
              <Users className="w-8 h-8 text-v-green opacity-60" />
            </div>
          </div>

          {/* Top Action */}
          <div className="card">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-xs font-medium text-v-muted uppercase">Top Action</p>
                <p className="text-sm font-semibold text-v-text mt-1 truncate">
                  {stats.top_action?.action || 'N/A'}
                </p>
                <p className="text-xs text-v-muted">{stats.top_action?.count || 0} times</p>
              </div>
              <TrendingUp className="w-8 h-8 text-v-purple opacity-60" />
            </div>
          </div>

          {/* Failed Actions */}
          <div className="card">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-xs font-medium text-v-muted uppercase">Failed Actions</p>
                <p className="text-2xl font-bold text-v-text mt-1">{stats.failed_actions}</p>
              </div>
              <AlertTriangle className="w-8 h-8 text-v-orange opacity-60" />
            </div>
          </div>

          {/* Suspicious Activity */}
          <div className="card">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-xs font-medium text-v-muted uppercase">Suspicious</p>
                <p className="text-2xl font-bold text-v-text mt-1">
                  {stats.suspicious_activity}
                </p>
              </div>
              <Shield className="w-8 h-8 text-v-red opacity-60" />
            </div>
          </div>
        </div>
      )}

      {/* Advanced Filters */}
      <div className="card">
        <button
          onClick={() => setShowFilters(!showFilters)}
          className="w-full flex items-center justify-between text-sm font-medium text-v-text mb-3"
        >
          <div className="flex items-center gap-2">
            <Filter size={14} className="text-v-muted" />
            <span>Advanced Filters</span>
          </div>
          <ChevronDown
            size={16}
            className={`text-v-muted transition-transform ${showFilters ? 'rotate-180' : ''}`}
          />
        </button>

        {showFilters && (
          <div className="space-y-3 pt-3 border-t border-v-grid/30">
            {/* Date Range Selection */}
            <div>
              <label className="block text-xs font-medium text-v-muted mb-1.5">
                Date Range
              </label>
              <div className="flex flex-wrap gap-2">
                {DATE_RANGES.map((range) => (
                  <button
                    key={range.label}
                    onClick={() => {
                      setDateRange(range.label)
                      setCustomDateFrom('')
                      setCustomDateTo('')
                      setPage(0)
                      // Calculate and set preset date
                      const from = new Date()
                      from.setHours(from.getHours() - range.hours)
                      setPresetDate(from.toISOString())
                    }}
                    className={`px-3 py-1.5 text-xs rounded-lg border transition-colors ${
                      dateRange === range.label && !customDateFrom && !customDateTo
                        ? 'bg-v-blue text-white border-v-blue'
                        : 'bg-v-bg text-v-text border-v-grid/40 hover:border-v-blue'
                    }`}
                  >
                    {range.label}
                  </button>
                ))}
              </div>
            </div>

            {/* Custom Date Range */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-v-muted mb-1.5">
                  Custom From
                </label>
                <input
                  type="datetime-local"
                  value={customDateFrom}
                  onChange={(e) => {
                    setCustomDateFrom(e.target.value)
                    setPage(0)
                  }}
                  className="input-field text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-v-muted mb-1.5">
                  Custom To
                </label>
                <input
                  type="datetime-local"
                  value={customDateTo}
                  onChange={(e) => {
                    setCustomDateTo(e.target.value)
                    setPage(0)
                  }}
                  className="input-field text-sm"
                />
              </div>
            </div>

            {/* Action & Entity Filters */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-v-muted mb-1.5">
                  Action (e.g. login, upload)
                </label>
                <input
                  type="text"
                  value={actionFilter}
                  onChange={(e) => {
                    setActionFilter(e.target.value)
                    setPage(0)
                  }}
                  placeholder="Filter by action..."
                  className="input-field text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-v-muted mb-1.5">
                  Entity Type (e.g. user, analysis)
                </label>
                <input
                  type="text"
                  value={entityFilter}
                  onChange={(e) => {
                    setEntityFilter(e.target.value)
                    setPage(0)
                  }}
                  placeholder="Filter by entity..."
                  className="input-field text-sm"
                />
              </div>
            </div>

            {/* Clear Filters */}
            {(actionFilter || entityFilter || customDateFrom || customDateTo) && (
              <button onClick={handleClearFilters} className="btn-secondary text-sm">
                Clear All Filters
              </button>
            )}
          </div>
        )}
      </div>

      {/* Export Button */}
      {logs.length > 0 && (
        <button
          onClick={() =>
            exportToCsv(
              'audit-log.csv',
              logs.map((l: AuditLog) => ({
                timestamp: l.timestamp || '',
                user: l.user_email || '',
                action: l.action,
                entity_type: l.entity_type || '',
                entity_id: l.entity_id || '',
                ip_address: l.ip_address || '',
              }))
            )
          }
          className="btn-secondary text-sm flex items-center gap-2"
        >
          <Download size={14} />
          Export Current Page CSV
        </button>
      )}

      {/* Loading State */}
      {isLoading && (
        <div className="card flex items-center justify-center py-16">
          <Loader2 className="w-8 h-8 text-v-blue animate-spin" />
        </div>
      )}

      {/* Error State */}
      {isError && (
        <div className="card flex flex-col items-center justify-center py-16 text-center">
          <AlertCircle className="w-12 h-12 text-v-red mb-4" />
          <p className="text-v-text font-medium">Failed to load audit logs</p>
          <p className="text-v-muted text-sm mt-1">You may not have admin access.</p>
        </div>
      )}

      {/* Empty State */}
      {!isLoading && !isError && logs.length === 0 && (
        <div className="card flex flex-col items-center justify-center py-16 text-center">
          <ScrollText className="w-12 h-12 text-v-muted mb-4" />
          <p className="text-v-text font-medium">No audit logs found</p>
          <p className="text-v-muted text-sm mt-1">Try adjusting your filters</p>
        </div>
      )}

      {/* Audit Log Table */}
      {logs.length > 0 && (
        <>
          <div className="card overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-v-grid/30">
                    <th className="px-3 py-2 text-xs font-semibold uppercase text-v-muted">
                      Timestamp
                    </th>
                    <th className="px-3 py-2 text-xs font-semibold uppercase text-v-muted">
                      User
                    </th>
                    <th className="px-3 py-2 text-xs font-semibold uppercase text-v-muted">
                      Action
                    </th>
                    <th className="px-3 py-2 text-xs font-semibold uppercase text-v-muted">
                      Entity
                    </th>
                    <th className="px-3 py-2 text-xs font-semibold uppercase text-v-muted">
                      IP
                    </th>
                    <th className="px-3 py-2 text-xs font-semibold uppercase text-v-muted">
                      Details
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-v-grid/20">
                  {logs.map((log: AuditLog) => (
                    <tr key={log.id} className="hover:bg-v-grid/10">
                      <td className="px-3 py-2 text-v-muted whitespace-nowrap text-xs">
                        {formatTimestamp(log.timestamp)}
                      </td>
                      <td className="px-3 py-2 text-v-text">{log.user_email || '-'}</td>
                      <td className="px-3 py-2">
                        <span
                          className={`inline-flex px-2 py-0.5 rounded-full text-xs font-medium ${
                            actionColors[log.action] || 'bg-v-grid/30 text-v-text'
                          }`}
                        >
                          {log.action}
                        </span>
                      </td>
                      <td className="px-3 py-2 text-v-muted text-xs">
                        {log.entity_type || '-'}
                        {log.entity_id && (
                          <span className="text-v-muted/50 ml-1">
                            ({log.entity_id.slice(0, 8)})
                          </span>
                        )}
                      </td>
                      <td className="px-3 py-2 text-v-muted text-xs">
                        {log.ip_address || '-'}
                      </td>
                      <td className="px-3 py-2">
                        <button
                          onClick={() => setSelectedLog(log)}
                          className="text-xs text-v-blue hover:underline"
                        >
                          View
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Pagination */}
          {totalPages > 1 && (
            <div className="flex items-center justify-between">
              <p className="text-xs text-v-muted">
                Showing {page * pageSize + 1}–{Math.min((page + 1) * pageSize, total)} of{' '}
                {total}
              </p>
              <div className="flex gap-2">
                <button
                  onClick={() => setPage(Math.max(0, page - 1))}
                  disabled={page === 0}
                  className="btn-secondary text-sm px-3 py-1 disabled:opacity-40"
                >
                  Prev
                </button>
                <button
                  onClick={() => setPage(Math.min(totalPages - 1, page + 1))}
                  disabled={page >= totalPages - 1}
                  className="btn-secondary text-sm px-3 py-1 disabled:opacity-40"
                >
                  Next
                </button>
              </div>
            </div>
          )}
        </>
      )}

      {/* Detail Modal */}
      {selectedLog && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <div className="bg-v-bg border border-v-grid rounded-xl max-w-2xl w-full max-h-[80vh] overflow-auto shadow-2xl">
            {/* Modal Header */}
            <div className="flex items-center justify-between p-6 border-b border-v-grid/30">
              <h2 className="text-lg font-bold text-v-text">Audit Log Details</h2>
              <button
                onClick={() => setSelectedLog(null)}
                className="text-v-muted hover:text-v-text"
              >
                <X size={20} />
              </button>
            </div>

            {/* Modal Body */}
            <div className="p-6 space-y-4">
              {/* Basic Info */}
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <p className="text-xs font-medium text-v-muted uppercase mb-1">
                    Timestamp
                  </p>
                  <p className="text-sm text-v-text">
                    {formatTimestamp(selectedLog.timestamp)}
                  </p>
                </div>
                <div>
                  <p className="text-xs font-medium text-v-muted uppercase mb-1">User</p>
                  <p className="text-sm text-v-text">{selectedLog.user_email || 'System'}</p>
                </div>
                <div>
                  <p className="text-xs font-medium text-v-muted uppercase mb-1">Action</p>
                  <span
                    className={`inline-flex px-2 py-0.5 rounded-full text-xs font-medium ${
                      actionColors[selectedLog.action] || 'bg-v-grid/30 text-v-text'
                    }`}
                  >
                    {selectedLog.action}
                  </span>
                </div>
                <div>
                  <p className="text-xs font-medium text-v-muted uppercase mb-1">
                    IP Address
                  </p>
                  <p className="text-sm text-v-text">{selectedLog.ip_address || '-'}</p>
                </div>
                <div>
                  <p className="text-xs font-medium text-v-muted uppercase mb-1">
                    Entity Type
                  </p>
                  <p className="text-sm text-v-text">{selectedLog.entity_type || '-'}</p>
                </div>
                <div>
                  <p className="text-xs font-medium text-v-muted uppercase mb-1">
                    Entity ID
                  </p>
                  <p className="text-sm text-v-text font-mono">
                    {selectedLog.entity_id || '-'}
                  </p>
                </div>
              </div>

              {/* Metadata */}
              {selectedLog.metadata && Object.keys(selectedLog.metadata).length > 0 && (
                <div>
                  <p className="text-xs font-medium text-v-muted uppercase mb-2">Metadata</p>
                  <pre className="bg-v-bg border border-v-grid/30 rounded-lg p-3 text-xs text-v-text overflow-auto">
                    {JSON.stringify(selectedLog.metadata, null, 2)}
                  </pre>
                </div>
              )}

              {/* Event ID */}
              <div>
                <p className="text-xs font-medium text-v-muted uppercase mb-1">Event ID</p>
                <div className="flex items-center gap-2">
                  <code className="text-xs text-v-text bg-v-bg border border-v-grid/30 px-2 py-1 rounded">
                    {selectedLog.id}
                  </code>
                  <button
                    onClick={() => {
                      navigator.clipboard.writeText(selectedLog.id)
                    }}
                    className="text-xs text-v-blue hover:underline"
                  >
                    Copy
                  </button>
                </div>
              </div>
            </div>

            {/* Modal Footer */}
            <div className="p-6 border-t border-v-grid/30">
              <button onClick={() => setSelectedLog(null)} className="btn-secondary w-full">
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
