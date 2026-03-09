import { useState } from 'react'
import { useQuery, useMutation } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import toast from 'react-hot-toast'
import { ArrowLeft, Search, Play, Calendar, Activity, CheckCircle, Settings } from 'lucide-react'
import { equipmentApi, Asset } from '../../services/equipmentApi'
import { analysisApi } from '../../services/analysisApi'
import { dataApi } from '../../services/dataApi'
import type { AnalysisPreview, BearingConfig } from '../../types/analysis'

const DRIVE_END_OPTIONS = ['MND', 'MDE', 'PND', 'PDE']

const DEFAULT_BEARING: BearingConfig = { rpm: 2980, bpfo: 3.089, bpfi: 4.910, bsf: 2.082, ftf: 0.3861 }

export default function NewAnalysisPage() {
  const navigate = useNavigate()

  const [selectedAssetId, setSelectedAssetId] = useState<string>('')
  const [selectedDriveEnds, setSelectedDriveEnds] = useState<string[]>([])
  const [dateFrom, setDateFrom] = useState<string>('')
  const [dateTo, setDateTo] = useState<string>('')
  const [preview, setPreview] = useState<AnalysisPreview | null>(null)
  const [bearing, setBearing] = useState<BearingConfig>(DEFAULT_BEARING)

  const { data: assets } = useQuery({
    queryKey: ['equipment'],
    queryFn: () => equipmentApi.list().then((r) => r.data),
  })

  const flattenAssets = (list: Asset[], depth = 0, parentName = ''): { id: string; name: string; depth: number; hasChildren: boolean; parentName: string; fullName: string; asset_type: string }[] => {
    const result: { id: string; name: string; depth: number; hasChildren: boolean; parentName: string; fullName: string; asset_type: string }[] = []
    for (const a of list) {
      const hasChildren = (a.children && a.children.length > 0) || false
      const fullName = parentName && depth > 0 ? `${a.name} (${parentName})` : a.name
      result.push({ id: a.id, name: a.name, depth, hasChildren, parentName, fullName, asset_type: a.asset_type })
      if (a.children) {
        result.push(...flattenAssets(a.children, depth + 1, a.name))
      }
    }
    return result
  }

  const flatAssets = assets ? flattenAssets(assets) : []

  // Only show machines in the equipment dropdown
  const equipmentAssets = flatAssets.filter(a => a.asset_type === 'machine')

  // Find the selected asset and its children in the tree
  const findAsset = (list: Asset[], id: string): Asset | null => {
    for (const a of list) {
      if (a.id === id) return a
      if (a.children) {
        const found = findAsset(a.children, id)
        if (found) return found
      }
    }
    return null
  }

  const selectedAsset = assets && selectedAssetId ? findAsset(assets, selectedAssetId) : null
  const childAssets = selectedAsset?.children ?? []

  // Resolve the effective asset_id: if user selected a parent and picked a drive end,
  // use the child asset matching the first drive end name
  const resolveChildId = (driveEnd: string): string | null => {
    const child = childAssets.find((c) => c.name.toUpperCase() === driveEnd.toUpperCase())
    return child?.id ?? null
  }

  // The effective asset used for data queries = first selected drive-end's child asset
  const effectiveAssetId = selectedDriveEnds.length > 0
    ? resolveChildId(selectedDriveEnds[0]) ?? selectedAssetId
    : selectedAssetId

  const { data: driveEndsData } = useQuery({
    queryKey: ['drive-ends', selectedAssetId],
    queryFn: () => dataApi.getDriveEnds(selectedAssetId).then((r) => r.data),
    enabled: !!selectedAssetId,
  })

  const { data: dateRangeData } = useQuery({
    queryKey: ['date-range', effectiveAssetId],
    queryFn: () => dataApi.getDateRange(effectiveAssetId).then((r) => r.data),
    enabled: !!effectiveAssetId,
  })

  const availableDriveEnds = childAssets.length > 0
    ? childAssets.map((c) => c.name)
    : driveEndsData?.drive_ends ?? DRIVE_END_OPTIONS

  const toggleDriveEnd = (de: string) => {
    setSelectedDriveEnds((prev) =>
      prev.includes(de) ? prev.filter((d) => d !== de) : [...prev, de]
    )
  }

  const previewMut = useMutation({
    mutationFn: () =>
      analysisApi.preview({
        asset_id: effectiveAssetId,
        drive_ends: selectedDriveEnds,
        date_from: dateFrom,
        date_to: dateTo,
      }).then((r) => r.data),
    onSuccess: (data) => {
      setPreview(data)
      toast.success('Preview loaded')
    },
    onError: (err: any) => {
      toast.error(err.response?.data?.detail || 'Preview failed')
    },
  })

  const runMut = useMutation({
    mutationFn: () =>
      analysisApi.run({
        asset_id: effectiveAssetId,
        drive_ends: selectedDriveEnds,
        date_from: dateFrom,
        date_to: dateTo,
        bearing_config: bearing,
      }).then((r) => r.data),
    onSuccess: (data) => {
      toast.success('Analysis complete')
      navigate(`/analysis/${data.id}`)
    },
    onError: (err: any) => {
      toast.error(err.response?.data?.detail || 'Failed to start analysis')
    },
  })

  const canSelectDriveEnds = !!selectedAssetId
  const canSelectDates = canSelectDriveEnds && selectedDriveEnds.length > 0
  const canPreview = canSelectDates && !!dateFrom && !!dateTo
  const canRun = canPreview && preview !== null

  const handleAssetChange = (assetId: string) => {
    setSelectedAssetId(assetId)
    setSelectedDriveEnds([])
    setDateFrom('')
    setDateTo('')
    setPreview(null)
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center gap-3">
        <button
          onClick={() => navigate('/')}
          className="text-v-muted hover:text-v-text transition-colors"
        >
          <ArrowLeft size={20} />
        </button>
        <div>
          <h1 className="text-2xl font-bold text-v-text">New Analysis</h1>
          <p className="text-sm text-v-muted mt-1">
            Select equipment, drive ends, and date range to run vibration analysis
          </p>
        </div>
      </div>

      {/* Step 1: Equipment Selection */}
      <div className="card">
        <div className="flex items-center gap-2 mb-3">
          <span className="flex items-center justify-center w-6 h-6 rounded-full bg-v-blue/20 text-v-blue text-xs font-bold">
            1
          </span>
          <h2 className="text-md font-semibold text-v-text">Select Equipment</h2>
        </div>
        <select
          className="input-field w-full max-w-md"
          value={selectedAssetId}
          onChange={(e) => handleAssetChange(e.target.value)}
        >
          <option value="">-- Select equipment --</option>
          {equipmentAssets.map((a) => (
            <option key={a.id} value={a.id}>
              {a.fullName}
            </option>
          ))}
        </select>
        {selectedAssetId && dateRangeData && (
          <p className="text-xs text-v-muted mt-2">
            Available data{effectiveAssetId !== selectedAssetId && selectedDriveEnds.length > 0 ? ` (${selectedDriveEnds[0]})` : ''}:
            {' '}{dateRangeData.min_date ?? 'N/A'} to {dateRangeData.max_date ?? 'N/A'}
            {' '}({dateRangeData.total_batches} batches)
          </p>
        )}
        {selectedAssetId && childAssets.length > 0 && selectedDriveEnds.length === 0 && (
          <p className="text-xs text-v-yellow mt-2">
            Select a drive end below to see available data for this equipment
          </p>
        )}
      </div>

      {/* Step 2: Drive End Selection */}
      <div className={`card transition-opacity ${canSelectDriveEnds ? 'opacity-100' : 'opacity-40 pointer-events-none'}`}>
        <div className="flex items-center gap-2 mb-3">
          <span className={`flex items-center justify-center w-6 h-6 rounded-full text-xs font-bold ${
            canSelectDriveEnds ? 'bg-v-blue/20 text-v-blue' : 'bg-v-grid/20 text-v-muted'
          }`}>
            2
          </span>
          <h2 className="text-md font-semibold text-v-text">Select Drive End(s)</h2>
        </div>
        <div className="flex flex-wrap gap-3">
          {availableDriveEnds.map((de) => (
            <label
              key={de}
              className={`flex items-center gap-2 px-4 py-2 rounded-lg border cursor-pointer transition-colors ${
                selectedDriveEnds.includes(de)
                  ? 'border-v-blue bg-v-blue/10 text-v-blue'
                  : 'border-v-grid/30 text-v-muted hover:border-v-grid'
              }`}
            >
              <input
                type="checkbox"
                checked={selectedDriveEnds.includes(de)}
                onChange={() => toggleDriveEnd(de)}
                className="sr-only"
              />
              <CheckCircle
                size={16}
                className={selectedDriveEnds.includes(de) ? 'text-v-blue' : 'text-v-grid'}
              />
              <span className="text-sm font-medium">{de}</span>
            </label>
          ))}
        </div>
        {selectedDriveEnds.length > 0 && (
          <p className="text-xs text-v-muted mt-2">
            Selected: {selectedDriveEnds.join(', ')}
          </p>
        )}
      </div>

      {/* Step 3: Date Range */}
      <div className={`card transition-opacity ${canSelectDates ? 'opacity-100' : 'opacity-40 pointer-events-none'}`}>
        <div className="flex items-center gap-2 mb-3">
          <span className={`flex items-center justify-center w-6 h-6 rounded-full text-xs font-bold ${
            canSelectDates ? 'bg-v-blue/20 text-v-blue' : 'bg-v-grid/20 text-v-muted'
          }`}>
            3
          </span>
          <h2 className="text-md font-semibold text-v-text">Select Date Range</h2>
        </div>
        <div className="flex flex-wrap items-end gap-4">
          <div>
            <label className="block text-xs text-v-muted mb-1">From</label>
            <div className="flex items-center gap-2">
              <Calendar size={16} className="text-v-muted" />
              <input
                type="date"
                className="input-field"
                value={dateFrom}
                onChange={(e) => {
                  setDateFrom(e.target.value)
                  setPreview(null)
                }}
                min={dateRangeData?.min_date ?? undefined}
                max={dateTo || (dateRangeData?.max_date ?? undefined)}
              />
            </div>
          </div>
          <div>
            <label className="block text-xs text-v-muted mb-1">To</label>
            <div className="flex items-center gap-2">
              <Calendar size={16} className="text-v-muted" />
              <input
                type="date"
                className="input-field"
                value={dateTo}
                onChange={(e) => {
                  setDateTo(e.target.value)
                  setPreview(null)
                }}
                min={dateFrom || (dateRangeData?.min_date ?? undefined)}
                max={dateRangeData?.max_date ?? undefined}
              />
            </div>
          </div>
          <button
            onClick={() => previewMut.mutate()}
            disabled={!canPreview || previewMut.isPending}
            className="btn-primary flex items-center gap-2"
          >
            <Search size={16} />
            {previewMut.isPending ? 'Loading...' : 'Preview Baseline'}
          </button>
        </div>
      </div>

      {/* Step 4 & 5: Preview Results + Run Analysis */}
      {preview && (
        <div className="space-y-4">
          {/* Baseline & Evaluation Cards */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="card border border-v-green/20">
              <div className="flex items-center gap-2 mb-2">
                <Activity size={16} className="text-v-green" />
                <h3 className="text-sm font-semibold text-v-green">Baseline</h3>
              </div>
              {preview.baseline_date ? (
                <>
                  <p className="text-2xl font-bold text-v-text">
                    {preview.baseline_rms?.toFixed(4) ?? 'N/A'}
                    <span className="text-sm font-normal text-v-muted ml-1">RMS</span>
                  </p>
                  <p className="text-xs text-v-muted mt-1">{preview.baseline_date}</p>
                </>
              ) : (
                <p className="text-sm text-v-muted">No baseline data available</p>
              )}
            </div>

            <div className="card border border-v-orange/20">
              <div className="flex items-center gap-2 mb-2">
                <Activity size={16} className="text-v-orange" />
                <h3 className="text-sm font-semibold text-v-orange">Evaluation</h3>
              </div>
              {preview.eval_date ? (
                <>
                  <p className="text-2xl font-bold text-v-text">
                    {preview.eval_rms?.toFixed(4) ?? 'N/A'}
                    <span className="text-sm font-normal text-v-muted ml-1">RMS</span>
                  </p>
                  <p className="text-xs text-v-muted mt-1">{preview.eval_date}</p>
                </>
              ) : (
                <p className="text-sm text-v-muted">No evaluation data available</p>
              )}
            </div>
          </div>

          {/* All Dates RMS Table */}
          {preview.all_dates.length > 0 && (
            <div className="card">
              <h3 className="text-md font-semibold text-v-text mb-3">
                All Measurements ({preview.total_measurements} total)
              </h3>
              <div className="max-h-64 overflow-y-auto">
                <table className="w-full text-sm">
                  <thead className="sticky top-0 bg-v-bg">
                    <tr className="border-b border-v-grid/30">
                      <th className="text-left py-2 pr-4 text-v-muted font-medium">Date</th>
                      <th className="text-right py-2 text-v-muted font-medium">RMS Value</th>
                      <th className="text-right py-2 pl-4 text-v-muted font-medium">Role</th>
                    </tr>
                  </thead>
                  <tbody>
                    {preview.all_dates.map((entry, i) => {
                      const isBaseline = entry.date === preview.baseline_date
                      const isEval = entry.date === preview.eval_date
                      return (
                        <tr
                          key={i}
                          className={`border-b border-v-grid/20 ${
                            isBaseline
                              ? 'bg-v-green/5'
                              : isEval
                              ? 'bg-v-orange/5'
                              : ''
                          }`}
                        >
                          <td className="py-1.5 pr-4 text-v-text">{entry.date}</td>
                          <td className="py-1.5 text-right font-mono text-v-text">
                            {entry.rms.toFixed(4)}
                          </td>
                          <td className="py-1.5 pl-4 text-right">
                            {isBaseline && (
                              <span className="text-xs font-medium text-v-green px-2 py-0.5 rounded bg-v-green/10">
                                Baseline
                              </span>
                            )}
                            {isEval && (
                              <span className="text-xs font-medium text-v-orange px-2 py-0.5 rounded bg-v-orange/10">
                                Evaluation
                              </span>
                            )}
                          </td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Step 5: Bearing Configuration */}
          <div className="card">
            <div className="flex items-center gap-2 mb-3">
              <span className="flex items-center justify-center w-6 h-6 rounded-full bg-v-blue/20 text-v-blue text-xs font-bold">
                5
              </span>
              <h2 className="text-md font-semibold text-v-text flex items-center gap-2">
                <Settings size={16} className="text-v-muted" />
                Bearing Configuration
              </h2>
            </div>
            <p className="text-xs text-v-muted mb-3">
              Enter bearing fault frequency multipliers (relative to shaft speed). Values are used for harmonic and sideband analysis.
            </p>
            <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
              <div>
                <label className="block text-xs text-v-muted mb-1">RPM</label>
                <input
                  type="number"
                  className="input-field w-full"
                  value={bearing.rpm}
                  onChange={(e) => setBearing({ ...bearing, rpm: Number(e.target.value) })}
                />
              </div>
              <div>
                <label className="block text-xs text-v-muted mb-1">BPFO (x)</label>
                <input
                  type="number"
                  step="0.001"
                  className="input-field w-full"
                  value={bearing.bpfo}
                  onChange={(e) => setBearing({ ...bearing, bpfo: Number(e.target.value) })}
                />
              </div>
              <div>
                <label className="block text-xs text-v-muted mb-1">BPFI (x)</label>
                <input
                  type="number"
                  step="0.001"
                  className="input-field w-full"
                  value={bearing.bpfi}
                  onChange={(e) => setBearing({ ...bearing, bpfi: Number(e.target.value) })}
                />
              </div>
              <div>
                <label className="block text-xs text-v-muted mb-1">BSF (x)</label>
                <input
                  type="number"
                  step="0.001"
                  className="input-field w-full"
                  value={bearing.bsf}
                  onChange={(e) => setBearing({ ...bearing, bsf: Number(e.target.value) })}
                />
              </div>
              <div>
                <label className="block text-xs text-v-muted mb-1">FTF (x)</label>
                <input
                  type="number"
                  step="0.0001"
                  className="input-field w-full"
                  value={bearing.ftf}
                  onChange={(e) => setBearing({ ...bearing, ftf: Number(e.target.value) })}
                />
              </div>
            </div>
            <div className="mt-2 text-xs text-v-muted">
              Computed: BPFO={((bearing.bpfo * bearing.rpm) / 60).toFixed(2)} Hz,
              BPFI={((bearing.bpfi * bearing.rpm) / 60).toFixed(2)} Hz,
              BSF={((bearing.bsf * bearing.rpm) / 60).toFixed(2)} Hz,
              FTF={((bearing.ftf * bearing.rpm) / 60).toFixed(2)} Hz
            </div>
          </div>

          {/* Run Analysis */}
          <div className="card border border-v-blue/20">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-md font-semibold text-v-text">Ready to Analyze</h3>
                <p className="text-sm text-v-muted mt-1">
                  Run full bearing fault diagnosis with the selected parameters
                </p>
              </div>
              <button
                onClick={() => runMut.mutate()}
                disabled={!canRun || runMut.isPending}
                className="btn-primary flex items-center gap-2"
              >
                <Play size={16} />
                {runMut.isPending ? 'Analyzing...' : 'Run Diagnosis'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
