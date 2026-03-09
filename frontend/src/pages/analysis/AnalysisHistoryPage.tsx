import { useState, useMemo } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import {
  Activity,
  Clock,
  AlertCircle,
  CheckCircle,
  XCircle,
  Loader2,
  Trash2,
  ChevronLeft,
  ChevronRight,
  Filter,
} from 'lucide-react'
import toast from 'react-hot-toast'
import { analysisApi } from '../../services/analysisApi'
import { equipmentApi } from '../../services/equipmentApi'
import type { Asset } from '../../services/equipmentApi'
import type { AnalysisSession } from '../../types/analysis'

const PAGE_SIZE = 20

const statusConfig: Record<
  AnalysisSession['status'],
  { label: string; color: string; icon: React.ReactNode }
> = {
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

const statusOptions = [
  { value: '', label: 'All Statuses' },
  { value: 'complete', label: 'Complete' },
  { value: 'running', label: 'Running' },
  { value: 'failed', label: 'Failed' },
  { value: 'pending', label: 'Pending' },
]

function formatDate(dateStr: string | null): string {
  if (!dateStr) return '-'
  const d = new Date(dateStr)
  return d.toLocaleDateString('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export default function AnalysisHistoryPage() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [page, setPage] = useState(0)
  const [statusFilter, setStatusFilter] = useState('')
  const [deleteConfirm, setDeleteConfirm] = useState<string | null>(null)

  const {
    data: sessions,
    isLoading,
    isError,
  } = useQuery({
    queryKey: ['analysis', 'history', page, statusFilter],
    queryFn: async () => {
      const res = await analysisApi.history({
        limit: PAGE_SIZE,
        offset: page * PAGE_SIZE,
        status: statusFilter || undefined,
      })
      return res.data
    },
    meta: {
      onError: () => {
        toast.error('Failed to load analysis history')
      },
    },
  })

  // Fetch equipment tree once to resolve UUIDs → names for every row
  const { data: equipmentTree } = useQuery({
    queryKey: ['equipment', 'list'],
    queryFn: () => equipmentApi.list().then(r => r.data),
    staleTime: 5 * 60 * 1000,
  })

  // Flatten tree into a lookup map: id → Asset
  const assetMap = useMemo(() => {
    const map = new Map<string, Asset>()
    const walk = (nodes: Asset[]) => {
      for (const node of nodes) {
        map.set(node.id, node)
        if (node.children?.length) walk(node.children)
      }
    }
    if (equipmentTree) walk(equipmentTree)
    return map
  }, [equipmentTree])

  // Resolve asset UUID to a readable label: "MachineName › DriveEnd"
  const resolveEquipmentLabel = (assetId: string): string => {
    const asset = assetMap.get(assetId)
    if (!asset) return assetId.slice(0, 8) + '…'
    const parent = asset.parent_id ? assetMap.get(asset.parent_id) : null
    return parent ? `${parent.name} › ${asset.name}` : asset.name
  }

  const deleteMutation = useMutation({
    mutationFn: (id: string) => analysisApi.delete(id),
    onSuccess: () => {
      toast.success('Analysis session deleted')
      setDeleteConfirm(null)
      queryClient.invalidateQueries({ queryKey: ['analysis', 'history'] })
    },
    onError: () => {
      toast.error('Failed to delete analysis session')
      setDeleteConfirm(null)
    },
  })

  const handleStatusChange = (value: string) => {
    setStatusFilter(value)
    setPage(0)
  }

  const hasMore = sessions && sessions.length === PAGE_SIZE

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between flex-wrap gap-4">
        <div>
          <h1 className="text-2xl font-bold text-v-text flex items-center gap-2">
            <Activity className="w-6 h-6 text-v-blue" />
            Analysis History
          </h1>
          <p className="text-v-muted mt-1">
            View past vibration analysis sessions and their results.
          </p>
        </div>
        {/* Status Filter */}
        <div className="flex items-center gap-2">
          <Filter className="w-4 h-4 text-v-muted" />
          <select
            value={statusFilter}
            onChange={(e) => handleStatusChange(e.target.value)}
            className="input-field text-sm py-1.5 px-3 min-w-[150px]"
          >
            {statusOptions.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Loading State */}
      {isLoading && (
        <div className="card flex items-center justify-center py-20">
          <Loader2 className="w-8 h-8 text-v-blue animate-spin" />
          <span className="ml-3 text-v-muted">Loading analysis history...</span>
        </div>
      )}

      {/* Error State */}
      {isError && (
        <div className="card flex flex-col items-center justify-center py-20 text-center">
          <AlertCircle className="w-12 h-12 text-v-red mb-4" />
          <p className="text-v-text font-medium">Failed to load analysis history</p>
          <p className="text-v-muted text-sm mt-1">
            Please try refreshing the page.
          </p>
        </div>
      )}

      {/* Empty State */}
      {!isLoading && !isError && sessions && sessions.length === 0 && (
        <div className="card flex flex-col items-center justify-center py-20 text-center">
          <Activity className="w-12 h-12 text-v-muted mb-4" />
          <p className="text-v-text font-medium text-lg">
            {statusFilter ? 'No analyses match this filter' : 'No analyses yet'}
          </p>
          <p className="text-v-muted text-sm mt-1">
            {statusFilter
              ? 'Try changing the status filter.'
              : 'Run your first vibration analysis to see results here.'}
          </p>
        </div>
      )}

      {/* Table */}
      {!isLoading && !isError && sessions && sessions.length > 0 && (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left">
              <thead>
                <tr className="border-b border-v-grid/30">
                  <th className="px-4 py-3 text-xs font-semibold uppercase tracking-wider text-v-muted">
                    Date
                  </th>
                  <th className="px-4 py-3 text-xs font-semibold uppercase tracking-wider text-v-muted">
                    Equipment
                  </th>
                  <th className="px-4 py-3 text-xs font-semibold uppercase tracking-wider text-v-muted">
                    Type
                  </th>
                  <th className="px-4 py-3 text-xs font-semibold uppercase tracking-wider text-v-muted">
                    Status
                  </th>
                  <th className="px-4 py-3 text-xs font-semibold uppercase tracking-wider text-v-muted">
                    Actions
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-v-grid/20">
                {sessions.map((session) => {
                  const status = statusConfig[session.status]
                  return (
                    <tr
                      key={session.id}
                      onClick={() => navigate(`/analysis/${session.id}`)}
                      className="hover:bg-v-grid/10 cursor-pointer transition-colors"
                    >
                      <td className="px-4 py-3 text-sm text-v-text whitespace-nowrap">
                        {formatDate(session.created_at)}
                      </td>
                      <td className="px-4 py-3 text-sm">
                        <span className="font-semibold text-v-text">
                          {resolveEquipmentLabel(session.asset_id)}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-sm text-v-muted">
                        {session.analysis_type ?? '-'}
                      </td>
                      <td className="px-4 py-3">
                        <span
                          className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium ${status.color}`}
                        >
                          {status.icon}
                          {status.label}
                        </span>
                      </td>
                      <td className="px-4 py-3">
                        <div className="flex items-center gap-2">
                          <button
                            className="btn-primary text-xs px-3 py-1"
                            onClick={(e) => {
                              e.stopPropagation()
                              navigate(`/analysis/${session.id}`)
                            }}
                          >
                            View
                          </button>
                          {deleteConfirm === session.id ? (
                            <div className="flex items-center gap-1" onClick={(e) => e.stopPropagation()}>
                              <button
                                className="text-xs px-2 py-1 bg-v-red text-white rounded hover:bg-v-red/80"
                                onClick={() => deleteMutation.mutate(session.id)}
                                disabled={deleteMutation.isPending}
                              >
                                {deleteMutation.isPending ? 'Deleting...' : 'Confirm'}
                              </button>
                              <button
                                className="text-xs px-2 py-1 bg-v-panel text-v-muted rounded border border-v-grid/30"
                                onClick={() => setDeleteConfirm(null)}
                              >
                                Cancel
                              </button>
                            </div>
                          ) : (
                            <button
                              className="p-1.5 text-v-muted hover:text-v-red hover:bg-v-red/10 rounded transition-colors"
                              onClick={(e) => {
                                e.stopPropagation()
                                setDeleteConfirm(session.id)
                              }}
                              title="Delete analysis"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>

          {/* Pagination */}
          <div className="flex items-center justify-between px-4 py-3 border-t border-v-grid/30">
            <p className="text-xs text-v-muted">
              Page {page + 1} · Showing {sessions.length} results
            </p>
            <div className="flex items-center gap-2">
              <button
                onClick={() => setPage((p) => Math.max(0, p - 1))}
                disabled={page === 0}
                className="p-1.5 rounded hover:bg-v-grid/20 disabled:opacity-30 disabled:cursor-not-allowed text-v-muted"
              >
                <ChevronLeft className="w-4 h-4" />
              </button>
              <button
                onClick={() => setPage((p) => p + 1)}
                disabled={!hasMore}
                className="p-1.5 rounded hover:bg-v-grid/20 disabled:opacity-30 disabled:cursor-not-allowed text-v-muted"
              >
                <ChevronRight className="w-4 h-4" />
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
