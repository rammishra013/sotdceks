import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { dataApi, type AutoDiscoverResponse } from '../../services/dataApi'
import { equipmentApi } from '../../services/equipmentApi'
import {
  Database, Upload, Clock, CheckCircle, XCircle, AlertTriangle,
  FileText, Trash2, CheckSquare, Square, Zap,
} from 'lucide-react'
import toast from 'react-hot-toast'

function formatBytes(bytes: number | null) {
  if (!bytes) return '—'
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

function formatDate(dateStr: string | null) {
  if (!dateStr) return '—'
  return new Date(dateStr).toLocaleString()
}

const STATUS_STYLES: Record<string, { icon: React.ReactNode; color: string }> = {
  success: { icon: <CheckCircle size={14} />, color: 'text-v-green' },
  complete: { icon: <CheckCircle size={14} />, color: 'text-v-green' },
  failed: { icon: <XCircle size={14} />, color: 'text-v-red' },
  processing: { icon: <Clock size={14} />, color: 'text-v-orange' },
  ingesting: { icon: <Clock size={14} />, color: 'text-v-orange' },
  pending: { icon: <AlertTriangle size={14} />, color: 'text-v-muted' },
}

export default function DataManagementPage() {
  const queryClient = useQueryClient()
  const [selected, setSelected] = useState<Set<string>>(new Set())
  const [bulkConfirm, setBulkConfirm] = useState(false)
  const [overallFile, setOverallFile] = useState<File | null>(null)
  const [timeFile, setTimeFile] = useState<File | null>(null)
  const [spectraFile, setSpectraFile] = useState<File | null>(null)
  const [uploading, setUploading] = useState(false)
  const [uploadProgress, setUploadProgress] = useState(0)
  const [uploadPhase, setUploadPhase] = useState<'idle' | 'uploading' | 'processing' | 'done'>('idle')
  const [autoDiscoverResult, setAutoDiscoverResult] = useState<AutoDiscoverResponse | null>(null)

  const { data: overview } = useQuery({
    queryKey: ['data-overview'],
    queryFn: () => dataApi.overview().then((r) => r.data),
  })

  const { data: logs, isLoading } = useQuery({
    queryKey: ['ingestion-logs'],
    queryFn: () => dataApi.logs(50).then((r) => r.data),
  })

  // Open upload section by default if no data exists
  const [showAutoDiscover, setShowAutoDiscover] = useState(true)

  const { data: equipSummary } = useQuery({
    queryKey: ['equipment', 'summary'],
    queryFn: () => equipmentApi.summary().then((r) => r.data),
  })

  const bulkDeleteMutation = useMutation({
    mutationFn: (ids: string[]) => dataApi.bulkDelete(ids),
    onSuccess: async () => {
      // Force immediate refetch of all queries (bypasses staleTime)
      await queryClient.refetchQueries({ queryKey: ['ingestion-logs'] })
      await queryClient.refetchQueries({ queryKey: ['data-overview'] })
      await queryClient.refetchQueries({ queryKey: ['equipment'] })
      await queryClient.refetchQueries({ queryKey: ['analysis'] })

      setSelected(new Set())
      setBulkConfirm(false)
      toast.success('Data deleted. Equipment auto-cleaned.')
    },
  })

  const batchIds = logs
    ?.map((l) => l.batch_id)
    .filter((id): id is string => id !== null) ?? []

  const toggleSelect = (id: string) => {
    setSelected((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  const toggleAll = () => {
    if (selected.size === batchIds.length) {
      setSelected(new Set())
    } else {
      setSelected(new Set(batchIds))
    }
  }

  const handleAutoDiscoverUpload = async () => {
    if (!overallFile || !timeFile || !spectraFile) {
      toast.error('Please select all three CSV files')
      return
    }

    setUploading(true)
    setAutoDiscoverResult(null)
    setUploadProgress(0)
    setUploadPhase('uploading')

    try {
      const response = await dataApi.autoDiscoverAndIngest(
        overallFile,
        timeFile,
        spectraFile,
        (progressEvent) => {
          if (progressEvent.total) {
            const pct = Math.round((progressEvent.loaded * 100) / progressEvent.total)
            setUploadProgress(pct)
            if (pct >= 100) {
              setUploadPhase('processing')
            }
          }
        },
      )
      setUploadPhase('done')
      setAutoDiscoverResult(response.data)
      toast.success(`Discovered ${response.data.discovered_equipment.length} equipment, ingested ${response.data.ingestion_results.length} batches`)

      // Force immediate refetch (bypasses staleTime)
      await queryClient.refetchQueries({ queryKey: ['data-overview'] })
      await queryClient.refetchQueries({ queryKey: ['ingestion-logs'] })
      await queryClient.refetchQueries({ queryKey: ['equipment'] })
      await queryClient.refetchQueries({ queryKey: ['analysis'] })

      // Clear files
      setOverallFile(null)
      setTimeFile(null)
      setSpectraFile(null)
    } catch (error: any) {
      toast.error('Auto-discovery failed: ' + (error.response?.data?.detail || error.message))
    } finally {
      setUploading(false)
      // Reset phase after a delay so user sees the result
      setTimeout(() => {
        if (uploadPhase !== 'done') setUploadPhase('idle')
      }, 500)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-v-text">Data Management</h1>
          <p className="text-sm text-v-muted mt-1">Upload CSV files to automatically discover equipment and ingest data</p>
        </div>
        <button
          onClick={() => setShowAutoDiscover(!showAutoDiscover)}
          className="btn-primary flex items-center gap-2"
        >
          <Upload size={16} /> {showAutoDiscover ? 'Hide Upload' : 'Upload Data'}
        </button>
      </div>

      {/* Auto-Discovery Upload Section */}
      {showAutoDiscover && (
        <div className="card border-2 border-v-blue/20">
          <div className="flex items-center gap-2 mb-4">
            <Zap size={20} className="text-v-blue" />
            <h2 className="text-lg font-semibold text-v-text">Upload & Auto-Discover Equipment</h2>
          </div>

          <div className="bg-v-grid/10 rounded-lg p-4 mb-4">
            <p className="text-sm text-v-text font-medium mb-2">
              How it works:
            </p>
            <ul className="text-sm text-v-muted space-y-1 list-disc list-inside">
              <li>Upload all three CSV files (Overall, Time, Spectra)</li>
              <li>System automatically detects equipment hierarchy from Point Path</li>
              <li>Equipment and measurement points are created automatically</li>
              <li>All data is ingested with proper associations</li>
              <li>Later, you can select equipment for analysis</li>
            </ul>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-4">
            {/* Overall File */}
            <div>
              <label className="block text-sm font-medium text-v-text mb-2">
                Overall CSV
              </label>
              <input
                type="file"
                accept=".csv"
                onChange={(e) => setOverallFile(e.target.files?.[0] || null)}
                className="w-full text-sm text-v-muted file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:text-sm file:font-medium file:bg-v-grid/20 file:text-v-text hover:file:bg-v-grid/30"
              />
              {overallFile && (
                <p className="text-xs text-v-green mt-1">✓ {overallFile.name}</p>
              )}
            </div>

            {/* Time File */}
            <div>
              <label className="block text-sm font-medium text-v-text mb-2">
                Time CSV
              </label>
              <input
                type="file"
                accept=".csv"
                onChange={(e) => setTimeFile(e.target.files?.[0] || null)}
                className="w-full text-sm text-v-muted file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:text-sm file:font-medium file:bg-v-grid/20 file:text-v-text hover:file:bg-v-grid/30"
              />
              {timeFile && (
                <p className="text-xs text-v-green mt-1">✓ {timeFile.name}</p>
              )}
            </div>

            {/* Spectra File */}
            <div>
              <label className="block text-sm font-medium text-v-text mb-2">
                Spectra CSV
              </label>
              <input
                type="file"
                accept=".csv"
                onChange={(e) => setSpectraFile(e.target.files?.[0] || null)}
                className="w-full text-sm text-v-muted file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:text-sm file:font-medium file:bg-v-grid/20 file:text-v-text hover:file:bg-v-grid/30"
              />
              {spectraFile && (
                <p className="text-xs text-v-green mt-1">✓ {spectraFile.name}</p>
              )}
            </div>
          </div>

          {/* File size summary */}
          {(overallFile || timeFile || spectraFile) && (
            <div className="text-xs text-v-muted mb-4">
              Total size: {formatBytes(
                (overallFile?.size || 0) + (timeFile?.size || 0) + (spectraFile?.size || 0)
              )}
              {overallFile && <span className="ml-3">Overall: {formatBytes(overallFile.size)}</span>}
              {timeFile && <span className="ml-3">Time: {formatBytes(timeFile.size)}</span>}
              {spectraFile && <span className="ml-3">Spectra: {formatBytes(spectraFile.size)}</span>}
            </div>
          )}

          {/* Upload progress */}
          {uploading && (
            <div className="mb-4">
              <div className="flex items-center justify-between text-sm mb-1">
                <span className="text-v-text font-medium">
                  {uploadPhase === 'uploading' && `Uploading files... ${uploadProgress}%`}
                  {uploadPhase === 'processing' && 'Processing data on server...'}
                  {uploadPhase === 'done' && 'Complete!'}
                </span>
                {uploadPhase === 'uploading' && (
                  <span className="text-v-muted text-xs">{uploadProgress}%</span>
                )}
              </div>
              <div className="w-full bg-v-grid/20 rounded-full h-2 overflow-hidden">
                <div
                  className={`h-full rounded-full transition-all duration-300 ${
                    uploadPhase === 'processing'
                      ? 'bg-v-orange animate-pulse w-full'
                      : uploadPhase === 'done'
                        ? 'bg-v-green w-full'
                        : 'bg-v-blue'
                  }`}
                  style={uploadPhase === 'uploading' ? { width: `${uploadProgress}%` } : undefined}
                />
              </div>
              {uploadPhase === 'processing' && (
                <p className="text-xs text-v-muted mt-1">
                  Discovering equipment hierarchy and ingesting measurements...
                </p>
              )}
            </div>
          )}

          <div className="flex items-center justify-between">
            <button
              onClick={handleAutoDiscoverUpload}
              disabled={uploading || !overallFile || !timeFile || !spectraFile}
              className="btn-primary flex items-center gap-2 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {uploading ? (
                <>
                  <Clock size={16} className="animate-spin" />
                  Processing...
                </>
              ) : (
                <>
                  <Zap size={16} />
                  Upload & Auto-Discover
                </>
              )}
            </button>

            {autoDiscoverResult && (
              <div className="text-sm">
                <span className="text-v-green font-medium">Success!</span>
                <span className="text-v-muted ml-2">
                  {autoDiscoverResult.discovered_equipment.length} equipment discovered,
                  {autoDiscoverResult.ingestion_results.length} batches ingested
                </span>
              </div>
            )}
          </div>

          {/* Results */}
          {autoDiscoverResult && autoDiscoverResult.discovered_equipment.length > 0 && (
            <div className="mt-4 border-t border-v-grid/30 pt-4">
              <h3 className="text-sm font-semibold text-v-text mb-2">Discovered Equipment:</h3>
              <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-2">
                {autoDiscoverResult.discovered_equipment.map((eq) => (
                  <div key={eq.id} className="bg-v-grid/10 rounded px-3 py-2">
                    <p className="text-xs font-medium text-v-text">{eq.code}</p>
                    <p className="text-[10px] text-v-muted truncate">{eq.name}</p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Overview Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <div className="card text-center">
          <Database size={20} className="text-v-blue mx-auto mb-2" />
          <p className="text-2xl font-bold text-v-text">{overview?.total_batches ?? 0}</p>
          <p className="text-xs text-v-muted">Data Batches</p>
        </div>
        <div className="card text-center">
          <FileText size={20} className="text-v-green mx-auto mb-2" />
          <p className="text-2xl font-bold text-v-text">{overview?.total_overall_measurements ?? 0}</p>
          <p className="text-xs text-v-muted">Overall Measurements</p>
        </div>
        <div className="card text-center">
          <FileText size={20} className="text-v-purple mx-auto mb-2" />
          <p className="text-2xl font-bold text-v-text">{overview?.total_spectra_measurements ?? 0}</p>
          <p className="text-xs text-v-muted">Spectra Measurements</p>
        </div>
        <div className="card text-center">
          <FileText size={20} className="text-v-orange mx-auto mb-2" />
          <p className="text-2xl font-bold text-v-text">{overview?.total_waveforms ?? 0}</p>
          <p className="text-xs text-v-muted">Waveforms</p>
        </div>
      </div>

      {/* Data Freshness */}
      <div className="card">
        <div className="flex items-center gap-3">
          <Clock size={18} className="text-v-muted" />
          <div>
            <p className="text-sm text-v-text">
              Last Ingestion: {overview?.latest_ingestion ? formatDate(overview.latest_ingestion) : 'No data uploaded yet'}
            </p>
            <p className="text-xs text-v-muted">
              Equipment: {equipSummary?.total_assets ?? 0} assets | {equipSummary?.total_machines ?? 0} machines
            </p>
          </div>
        </div>
      </div>

      {/* Ingestion Logs */}
      <div className="card">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold text-v-text">Upload History</h2>
          <div className="flex items-center gap-2">
            {selected.size > 0 && (
              bulkConfirm ? (
                <div className="flex items-center gap-2 text-sm">
                  <span className="text-v-red">Delete {selected.size} batch(es)?</span>
                  <button
                    onClick={() => bulkDeleteMutation.mutate([...selected])}
                    disabled={bulkDeleteMutation.isPending}
                    className="text-v-red font-medium hover:underline"
                  >
                    {bulkDeleteMutation.isPending ? 'Deleting...' : 'Yes'}
                  </button>
                  <button
                    onClick={() => setBulkConfirm(false)}
                    className="text-v-muted hover:text-v-text"
                  >
                    No
                  </button>
                </div>
              ) : (
                <button
                  onClick={() => setBulkConfirm(true)}
                  className="flex items-center gap-1 text-sm text-v-red hover:text-v-red/80"
                >
                  <Trash2 size={14} /> Delete Selected ({selected.size})
                </button>
              )
            )}
          </div>
        </div>

        {isLoading ? (
          <p className="text-sm text-v-muted">Loading...</p>
        ) : logs && logs.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-v-muted border-b border-v-grid/30">
                  <th className="pb-2 font-medium w-8">
                    <button onClick={toggleAll} className="text-v-muted hover:text-v-text">
                      {selected.size === batchIds.length && batchIds.length > 0 ? (
                        <CheckSquare size={16} className="text-v-blue" />
                      ) : (
                        <Square size={16} />
                      )}
                    </button>
                  </th>
                  <th className="pb-2 font-medium">File</th>
                  <th className="pb-2 font-medium">Type</th>
                  <th className="pb-2 font-medium">Size</th>
                  <th className="pb-2 font-medium">Rows</th>
                  <th className="pb-2 font-medium">Status</th>
                  <th className="pb-2 font-medium">Date</th>
                </tr>
              </thead>
              <tbody>
                {logs.map((log) => {
                  const s = STATUS_STYLES[log.status || ''] || STATUS_STYLES.pending
                  const isSelected = log.batch_id ? selected.has(log.batch_id) : false
                  return (
                    <tr key={log.id} className={`border-b border-v-grid/20 hover:bg-v-grid/10 ${isSelected ? 'bg-v-blue/5' : ''}`}>
                      <td className="py-2">
                        {log.batch_id && (
                          <button onClick={() => toggleSelect(log.batch_id!)} className="text-v-muted hover:text-v-text">
                            {isSelected ? (
                              <CheckSquare size={16} className="text-v-blue" />
                            ) : (
                              <Square size={16} />
                            )}
                          </button>
                        )}
                      </td>
                      <td className="py-2 text-v-text">{log.original_filename || '—'}</td>
                      <td className="py-2 text-v-muted">{log.file_type || '—'}</td>
                      <td className="py-2 text-v-muted">{formatBytes(log.file_size_bytes)}</td>
                      <td className="py-2 text-v-muted">{log.rows_inserted ?? '—'}</td>
                      <td className="py-2">
                        <span className={`flex items-center gap-1 ${s.color}`}>
                          {s.icon} {log.status}
                        </span>
                      </td>
                      <td className="py-2 text-v-muted text-xs">{formatDate(log.started_at)}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="text-center py-8">
            <p className="text-sm text-v-muted mb-3">No upload history yet.</p>
            <button
              onClick={() => setShowAutoDiscover(true)}
              className="btn-primary text-sm"
            >
              <Upload size={14} className="inline mr-1" /> Upload First File
            </button>
          </div>
        )}
      </div>
    </div>
  )
}
