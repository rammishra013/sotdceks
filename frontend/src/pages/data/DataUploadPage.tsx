import { useState, useCallback } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { dataApi } from '../../services/dataApi'
import { equipmentApi, Asset } from '../../services/equipmentApi'
import toast from 'react-hot-toast'
import { Upload, FileText, CheckCircle, XCircle, Trash2, ArrowLeft } from 'lucide-react'
import { useNavigate } from 'react-router-dom'

export default function DataUploadPage() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [selectedAssetId, setSelectedAssetId] = useState<string>('')
  const [files, setFiles] = useState<File[]>([])
  const [results, setResults] = useState<any[]>([])
  const [dragOver, setDragOver] = useState(false)

  const { data: assets } = useQuery({
    queryKey: ['equipment'],
    queryFn: () => equipmentApi.list().then((r) => r.data),
  })

  // Flatten tree for select dropdown, excluding location/area/plant parent nodes
  const flattenAssets = (
    list: Asset[],
    depth = 0,
  ): { id: string; name: string; depth: number; asset_type: string }[] => {
    const result: { id: string; name: string; depth: number; asset_type: string }[] = []
    for (const a of list) {
      const skip = ['location', 'area', 'plant'].includes(a.asset_type)
      if (!skip) {
        result.push({ id: a.id, name: a.name, depth, asset_type: a.asset_type })
      }
      if (a.children) {
        result.push(...flattenAssets(a.children, skip ? 0 : depth + 1))
      }
    }
    return result
  }

  const flatAssets = assets ? flattenAssets(assets) : []

  const uploadMut = useMutation({
    mutationFn: async () => {
      if (!selectedAssetId) throw new Error('Select an equipment first')
      if (files.length === 0) throw new Error('Select at least one file')

      const uploadResults = []
      for (const file of files) {
        try {
          const { data } = await dataApi.upload(selectedAssetId, file)
          uploadResults.push({ ...data, filename: file.name, success: true })
        } catch (err: any) {
          uploadResults.push({
            filename: file.name,
            success: false,
            error: err.response?.data?.detail || err.message,
          })
        }
      }
      return uploadResults
    },
    onSuccess: (data) => {
      setResults(data)
      const success = data.filter((r) => r.success).length
      const failed = data.filter((r) => !r.success).length
      if (success > 0) toast.success(`${success} file(s) uploaded successfully`)
      if (failed > 0) toast.error(`${failed} file(s) failed`)
      queryClient.invalidateQueries({ queryKey: ['data-overview'] })
      queryClient.invalidateQueries({ queryKey: ['ingestion-logs'] })
      setFiles([])
    },
    onError: (err: any) => toast.error(err.message || 'Upload failed'),
  })

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    setDragOver(false)
    const droppedFiles = Array.from(e.dataTransfer.files).filter((f) =>
      f.name.toLowerCase().endsWith('.csv')
    )
    if (droppedFiles.length === 0) {
      toast.error('Only CSV files are supported')
      return
    }
    setFiles((prev) => [...prev, ...droppedFiles])
  }, [])

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const selected = Array.from(e.target.files || [])
    setFiles((prev) => [...prev, ...selected])
    e.target.value = ''
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <button onClick={() => navigate('/data-management')} className="text-v-muted hover:text-v-text">
          <ArrowLeft size={20} />
        </button>
        <div>
          <h1 className="text-2xl font-bold text-v-text">Upload Data</h1>
          <p className="text-sm text-v-muted mt-1">Upload CSV files (Overall, Time, Spectra) for ingestion</p>
        </div>
      </div>

      {/* Equipment selector */}
      <div className="card">
        <label className="block text-sm text-v-muted mb-2">Target Equipment</label>
        <select
          className="input-field w-full max-w-md"
          value={selectedAssetId}
          onChange={(e) => setSelectedAssetId(e.target.value)}
        >
          <option value="">— Select equipment —</option>
          {flatAssets.map((a) => (
            <option key={a.id} value={a.id}>
              {'  '.repeat(a.depth)}{a.name}
              {a.asset_type === 'measurement_channel' ? ` [${a.asset_type.replace('_', ' ')}]` : ''}
            </option>
          ))}
        </select>
      </div>

      {/* Drop zone */}
      <div
        className={`card border-2 border-dashed transition-colors cursor-pointer ${
          dragOver
            ? 'border-v-blue bg-v-blue/5'
            : 'border-v-grid/30 hover:border-v-grid/50'
        }`}
        onDrop={handleDrop}
        onDragOver={(e) => { e.preventDefault(); setDragOver(true) }}
        onDragLeave={() => setDragOver(false)}
        onClick={() => document.getElementById('file-input')?.click()}
      >
        <div className="text-center py-12">
          <Upload size={40} className="mx-auto text-v-muted mb-4" />
          <p className="text-v-text font-medium">Drag & drop CSV files here</p>
          <p className="text-sm text-v-muted mt-1">or click to browse</p>
          <p className="text-xs text-v-muted mt-3">
            Supported: Export_Overall.csv, Export_Time.csv, Export_Spectra.csv
          </p>
        </div>
        <input
          id="file-input"
          type="file"
          accept=".csv"
          multiple
          className="hidden"
          onChange={handleFileSelect}
        />
      </div>

      {/* Selected files */}
      {files.length > 0 && (
        <div className="card">
          <h3 className="text-md font-semibold text-v-text mb-3">
            Selected Files ({files.length})
          </h3>
          <div className="space-y-2">
            {files.map((f, i) => (
              <div key={i} className="flex items-center justify-between py-2 border-b border-v-grid/20">
                <div className="flex items-center gap-2">
                  <FileText size={16} className="text-v-muted" />
                  <span className="text-sm text-v-text">{f.name}</span>
                  <span className="text-xs text-v-muted">
                    ({(f.size / 1024).toFixed(1)} KB)
                  </span>
                </div>
                <button
                  onClick={() => setFiles(files.filter((_, idx) => idx !== i))}
                  className="text-v-muted hover:text-v-red"
                >
                  <Trash2 size={14} />
                </button>
              </div>
            ))}
          </div>
          <div className="mt-4 flex items-center gap-3">
            <button
              onClick={() => uploadMut.mutate()}
              disabled={!selectedAssetId || uploadMut.isPending}
              className="btn-primary flex items-center gap-2"
            >
              <Upload size={16} />
              {uploadMut.isPending ? 'Uploading...' : `Upload ${files.length} File(s)`}
            </button>
            {!selectedAssetId && (
              <span className="text-sm text-v-orange">Please select target equipment first</span>
            )}
          </div>
        </div>
      )}

      {/* Results */}
      {results.length > 0 && (
        <div className="card">
          <h3 className="text-md font-semibold text-v-text mb-3">Upload Results</h3>
          <div className="space-y-2">
            {results.map((r, i) => (
              <div key={i} className="flex items-center gap-3 py-2 border-b border-v-grid/20">
                {r.success ? (
                  <CheckCircle size={16} className="text-v-green" />
                ) : (
                  <XCircle size={16} className="text-v-red" />
                )}
                <span className="text-sm text-v-text flex-1">{r.filename}</span>
                {r.success ? (
                  <span className="text-xs text-v-green">
                    {r.file_type} — {r.rows_inserted} rows
                  </span>
                ) : (
                  <span className="text-xs text-v-red">{r.error}</span>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
