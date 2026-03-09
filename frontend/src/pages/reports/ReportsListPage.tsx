import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import {
  FileText,
  Download,
  Loader2,
  AlertCircle,
  Calendar,
  HardDrive,
  Trash2,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react'
import toast from 'react-hot-toast'
import { reportApi, type ReportResponse } from '../../services/reportApi'

const PAGE_SIZE = 12

const stageConfig: Record<number, { label: string; color: string }> = {
  1: { label: 'Good', color: 'bg-v-green/20 text-v-green' },
  2: { label: 'Fair', color: 'bg-v-yellow/20 text-v-yellow' },
  3: { label: 'Alert', color: 'bg-v-orange/20 text-v-orange' },
  4: { label: 'Danger', color: 'bg-v-red/20 text-v-red' },
}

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

function formatFileSize(bytes: number | null): string {
  if (!bytes) return '-'
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

function ReportCard({
  report,
  onDelete,
  isDeleting,
}: {
  report: ReportResponse
  onDelete: (id: string) => void
  isDeleting: boolean
}) {
  const stage = report.condition_stage ? stageConfig[report.condition_stage] : null
  const [confirmDelete, setConfirmDelete] = useState(false)

  const handleDownload = () => {
    if (report.download_url) {
      window.open(report.download_url, '_blank')
    } else {
      toast.error('Download not available')
    }
  }

  return (
    <div className="card hover:ring-1 hover:ring-v-blue/30 transition-all">
      {/* Header */}
      <div className="flex items-start justify-between mb-4">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-lg bg-v-blue/20 flex items-center justify-center">
            <FileText className="w-5 h-5 text-v-blue" />
          </div>
          <div>
            <h3 className="text-v-text font-semibold text-sm">
              {report.equipment_name || 'Equipment Report'}
            </h3>
            {report.drive_end && (
              <p className="text-v-muted text-xs mt-0.5">{report.drive_end}</p>
            )}
          </div>
        </div>
        <div className="flex items-center gap-2">
          {stage && (
            <span
              className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${stage.color}`}
            >
              Stage {report.condition_stage} — {report.condition_label || stage.label}
            </span>
          )}
          {confirmDelete ? (
            <div className="flex items-center gap-1">
              <button
                className="text-xs px-2 py-1 bg-v-red text-white rounded hover:bg-v-red/80"
                onClick={() => onDelete(report.id)}
                disabled={isDeleting}
              >
                {isDeleting ? '...' : 'Yes'}
              </button>
              <button
                className="text-xs px-2 py-1 bg-v-panel text-v-muted rounded border border-v-grid/30"
                onClick={() => setConfirmDelete(false)}
              >
                No
              </button>
            </div>
          ) : (
            <button
              onClick={() => setConfirmDelete(true)}
              className="p-1.5 text-v-muted hover:text-v-red hover:bg-v-red/10 rounded transition-colors"
              title="Delete report"
            >
              <Trash2 className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
      </div>

      {/* Info Grid */}
      <div className="grid grid-cols-2 gap-3 mb-4 text-sm">
        {report.overall_score != null && (
          <div>
            <span className="text-v-muted text-xs">Overall Score</span>
            <p className="text-v-text font-mono font-semibold">{report.overall_score.toFixed(1)}</p>
          </div>
        )}
        <div>
          <span className="text-v-muted text-xs">Format</span>
          <p className="text-v-text uppercase font-mono">{report.format || 'PDF'}</p>
        </div>
        <div className="flex items-center gap-1.5">
          <Calendar className="w-3.5 h-3.5 text-v-muted" />
          <span className="text-v-muted text-xs">{formatDate(report.created_at)}</span>
        </div>
        <div className="flex items-center gap-1.5">
          <HardDrive className="w-3.5 h-3.5 text-v-muted" />
          <span className="text-v-muted text-xs">{formatFileSize(report.file_size_bytes)}</span>
        </div>
      </div>

      {/* Download Button */}
      {report.status === 'complete' && report.download_url && (
        <button
          onClick={handleDownload}
          className="btn-primary w-full text-sm flex items-center justify-center gap-2"
        >
          <Download className="w-4 h-4" />
          Download Report
        </button>
      )}
      {report.status === 'pending' && (
        <div className="flex items-center justify-center gap-2 py-2 text-v-muted text-sm">
          <Loader2 className="w-4 h-4 animate-spin" />
          Generating...
        </div>
      )}
      {report.status === 'failed' && (
        <div className="flex items-center justify-center gap-2 py-2 text-v-red text-sm">
          <AlertCircle className="w-4 h-4" />
          Generation failed
        </div>
      )}
    </div>
  )
}

export default function ReportsListPage() {
  const queryClient = useQueryClient()
  const [page, setPage] = useState(0)

  const {
    data,
    isLoading,
    isError,
  } = useQuery({
    queryKey: ['reports', page],
    queryFn: async () => {
      const res = await reportApi.list({
        limit: PAGE_SIZE,
        offset: page * PAGE_SIZE,
      })
      return res.data
    },
    meta: {
      onError: () => toast.error('Failed to load reports'),
    },
  })

  const reports = data?.reports ?? []
  const total = data?.total ?? 0
  const totalPages = Math.ceil(total / PAGE_SIZE)

  const deleteMutation = useMutation({
    mutationFn: (id: string) => reportApi.delete(id),
    onSuccess: () => {
      toast.success('Report deleted')
      queryClient.invalidateQueries({ queryKey: ['reports'] })
    },
    onError: () => toast.error('Failed to delete report'),
  })

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-v-text flex items-center gap-2">
            <FileText className="w-6 h-6 text-v-blue" />
            Reports
          </h1>
          <p className="text-v-muted mt-1">
            Download generated bearing condition monitoring reports.
          </p>
        </div>
        {total > 0 && (
          <p className="text-sm text-v-muted">{total} report{total !== 1 ? 's' : ''}</p>
        )}
      </div>

      {/* Loading */}
      {isLoading && (
        <div className="card flex items-center justify-center py-20">
          <Loader2 className="w-8 h-8 text-v-blue animate-spin" />
          <span className="ml-3 text-v-muted">Loading reports...</span>
        </div>
      )}

      {/* Error */}
      {isError && (
        <div className="card flex flex-col items-center justify-center py-20 text-center">
          <AlertCircle className="w-12 h-12 text-v-red mb-4" />
          <p className="text-v-text font-medium">Failed to load reports</p>
          <p className="text-v-muted text-sm mt-1">Please try refreshing the page.</p>
        </div>
      )}

      {/* Empty */}
      {!isLoading && !isError && reports.length === 0 && (
        <div className="card flex flex-col items-center justify-center py-20 text-center">
          <FileText className="w-12 h-12 text-v-muted mb-4" />
          <p className="text-v-text font-medium text-lg">No reports yet</p>
          <p className="text-v-muted text-sm mt-1">
            Generate a report from a completed analysis to see it here.
          </p>
        </div>
      )}

      {/* Report Grid */}
      {!isLoading && !isError && reports.length > 0 && (
        <>
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {reports.map((report) => (
              <ReportCard
                key={report.id}
                report={report}
                onDelete={(id) => deleteMutation.mutate(id)}
                isDeleting={deleteMutation.isPending}
              />
            ))}
          </div>

          {/* Pagination */}
          {totalPages > 1 && (
            <div className="flex items-center justify-between">
              <p className="text-xs text-v-muted">
                Page {page + 1} of {totalPages}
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
                  onClick={() => setPage((p) => Math.min(totalPages - 1, p + 1))}
                  disabled={page >= totalPages - 1}
                  className="p-1.5 rounded hover:bg-v-grid/20 disabled:opacity-30 disabled:cursor-not-allowed text-v-muted"
                >
                  <ChevronRight className="w-4 h-4" />
                </button>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  )
}
