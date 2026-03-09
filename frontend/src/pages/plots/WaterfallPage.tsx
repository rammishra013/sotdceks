import { useState } from 'react'
import { useQuery, useMutation } from '@tanstack/react-query'
import { equipmentApi, Asset } from '../../services/equipmentApi'
import { dataApi } from '../../services/dataApi'
import { analysisApi } from '../../services/analysisApi'
import type { WaterfallData } from '../../types/analysis'
import WaterfallChart from '../../components/charts/WaterfallChart'
import toast from 'react-hot-toast'
import { BarChart3, Play, Loader2, Info } from 'lucide-react'

const DATA_TYPES = [
  { value: 'velocity', label: 'Velocity' },
  { value: 'acceleration', label: 'Acceleration' },
  { value: 'envelope', label: 'Envelope' },
]

export default function WaterfallPage() {
  const [selectedAssetId, setSelectedAssetId] = useState<string>('')
  const [dataType, setDataType] = useState<string>('velocity')
  const [dateFrom, setDateFrom] = useState<string>('')
  const [dateTo, setDateTo] = useState<string>('')
  const [maxFreq, setMaxFreq] = useState<number | ''>('')
  const [viewMode, setViewMode] = useState<'2d' | '3d'>('2d')
  const [result, setResult] = useState<WaterfallData | null>(null)

  const { data: assets } = useQuery({
    queryKey: ['equipment'],
    queryFn: () => equipmentApi.list().then((r) => r.data),
  })

  const flattenAssets = (
    list: Asset[],
    depth = 0
  ): { id: string; name: string; depth: number; asset_type: string }[] => {
    const result: { id: string; name: string; depth: number; asset_type: string }[] = []
    for (const a of list) {
      result.push({ id: a.id, name: a.name, depth, asset_type: a.asset_type })
      if (a.children) {
        result.push(...flattenAssets(a.children, depth + 1))
      }
    }
    return result
  }

  const flatAssets = assets
    ? flattenAssets(assets).filter(a => ['machine', 'drive_end'].includes(a.asset_type))
    : []

  // Fetch date range when asset is selected
  const { isLoading: dateRangeLoading } = useQuery({
    queryKey: ['date-range', selectedAssetId],
    queryFn: () =>
      dataApi.getDateRange(selectedAssetId).then((r) => {
        if (r.data.min_date) setDateFrom(r.data.min_date.slice(0, 10))
        if (r.data.max_date) setDateTo(r.data.max_date.slice(0, 10))
        return r.data
      }),
    enabled: !!selectedAssetId,
  })

  const computeMut = useMutation({
    mutationFn: () => {
      const apiFn = viewMode === '3d' ? analysisApi.waterfall3d : analysisApi.waterfall2d
      return apiFn({
        asset_id: selectedAssetId,
        date_from: dateFrom,
        date_to: dateTo,
        data_type: dataType,
        max_freq: maxFreq || undefined,
      })
    },
    onSuccess: ({ data }) => {
      setResult(data)
    },
    onError: (err: any) => {
      toast.error(
        err.response?.data?.detail || err.message || 'Failed to compute Waterfall'
      )
    },
  })

  const handleAssetChange = (assetId: string) => {
    setSelectedAssetId(assetId)
    setDateFrom('')
    setDateTo('')
    setResult(null)
  }

  const handleCompute = () => {
    if (!selectedAssetId) {
      toast.error('Please select an equipment')
      return
    }
    if (!dateFrom || !dateTo) {
      toast.error('Please select a date range')
      return
    }
    computeMut.mutate()
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-v-text flex items-center gap-2">
          <BarChart3 size={24} className="text-v-blue" />
          Waterfall Plot
        </h1>
        <p className="text-sm text-v-muted mt-1">
          View frequency amplitude over time as a 2D heatmap or 3D surface plot
        </p>
      </div>

      {/* Controls */}
      <div className="card">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {/* Equipment selector */}
          <div>
            <label className="block text-sm text-v-muted mb-2">Equipment</label>
            <select
              className="input-field w-full"
              value={selectedAssetId}
              onChange={(e) => handleAssetChange(e.target.value)}
            >
              <option value="">-- Select equipment --</option>
              {flatAssets.map((a) => (
                <option key={a.id} value={a.id}>
                  {'\u00A0\u00A0'.repeat(a.depth)}
                  {a.name}
                </option>
              ))}
            </select>
          </div>

          {/* Data type selector */}
          <div>
            <label className="block text-sm text-v-muted mb-2">Data Type</label>
            <select
              className="input-field w-full"
              value={dataType}
              onChange={(e) => {
                setDataType(e.target.value)
                setResult(null)
              }}
            >
              {DATA_TYPES.map((dt) => (
                <option key={dt.value} value={dt.value}>
                  {dt.label}
                </option>
              ))}
            </select>
          </div>

          {/* Date From */}
          <div>
            <label className="block text-sm text-v-muted mb-2">Date From</label>
            <input
              type="date"
              className="input-field w-full"
              value={dateFrom}
              onChange={(e) => setDateFrom(e.target.value)}
              disabled={!selectedAssetId || dateRangeLoading}
            />
          </div>

          {/* Date To */}
          <div>
            <label className="block text-sm text-v-muted mb-2">Date To</label>
            <input
              type="date"
              className="input-field w-full"
              value={dateTo}
              onChange={(e) => setDateTo(e.target.value)}
              disabled={!selectedAssetId || dateRangeLoading}
            />
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mt-4">
          {/* Max Frequency */}
          <div>
            <label className="block text-sm text-v-muted mb-2">Max Frequency</label>
            <input
              type="number"
              className="input-field w-full"
              placeholder="auto"
              value={maxFreq}
              onChange={(e) =>
                setMaxFreq(e.target.value === '' ? '' : Number(e.target.value))
              }
              min={0}
            />
          </div>

          {/* View Mode toggle */}
          <div>
            <label className="block text-sm text-v-muted mb-2">View Mode</label>
            <div className="flex">
              <button
                className={`flex-1 px-4 py-2 text-sm font-medium rounded-l-lg border ${
                  viewMode === '2d'
                    ? 'bg-v-blue text-white border-v-blue'
                    : 'bg-transparent text-v-muted border-v-grid hover:text-v-text'
                }`}
                onClick={() => setViewMode('2d')}
              >
                2D
              </button>
              <button
                className={`flex-1 px-4 py-2 text-sm font-medium rounded-r-lg border border-l-0 ${
                  viewMode === '3d'
                    ? 'bg-v-blue text-white border-v-blue'
                    : 'bg-transparent text-v-muted border-v-grid hover:text-v-text'
                }`}
                onClick={() => setViewMode('3d')}
              >
                3D
              </button>
            </div>
          </div>

          {/* Spacer */}
          <div className="hidden lg:block" />

          {/* Compute button */}
          <div className="flex items-end">
            <button
              onClick={handleCompute}
              disabled={
                !selectedAssetId || !dateFrom || !dateTo || computeMut.isPending
              }
              className="btn-primary flex items-center gap-2 w-full justify-center"
            >
              {computeMut.isPending ? (
                <>
                  <Loader2 size={16} className="animate-spin" />
                  Computing...
                </>
              ) : (
                <>
                  <Play size={16} />
                  Compute
                </>
              )}
            </button>
          </div>
        </div>
      </div>

      {/* Chart */}
      {result && (
        <div className="card">
          <WaterfallChart
            frequencies={result.frequencies}
            timestamps={result.timestamps}
            amplitudesMatrix={result.amplitudes_matrix}
            unit={result.unit}
            mode={viewMode}
          />
        </div>
      )}

      {result && (
        <div className="flex gap-3 p-4 rounded-xl border border-v-blue/15 bg-v-blue/5">
          <Info className="w-4 h-4 text-v-blue mt-0.5 shrink-0" />
          <div className="space-y-2 text-sm">
            <p className="font-semibold text-v-text">How to Read the Waterfall Plot</p>
            <p className="text-v-muted leading-relaxed">
              The waterfall plot stacks <span className="text-v-text font-medium">FFT spectra over time</span>. Each horizontal slice is the frequency spectrum of one recording — X-axis = frequency (Hz), Y-axis = measurement date/time, amplitude = vibration level. This allows you to track how the frequency content <span className="text-v-text font-medium">evolves over weeks or months</span>.
            </p>
            <p className="text-v-muted leading-relaxed">
              Look for <span className="text-v-text font-medium">growing peaks at bearing fault frequencies</span> (BPFO, BPFI, BSF, FTF × RPM) — a peak that appears and grows over time confirms a developing fault. The <span className="text-v-text font-medium">3D view</span> makes it easier to see height (amplitude) trends visually; the <span className="text-v-text font-medium">2D view</span> is better for reading exact frequencies. Use the date range to zoom into a period of interest.
            </p>
          </div>
        </div>
      )}

      {/* Empty state */}
      {!result && !computeMut.isPending && (
        <div className="card text-center py-16">
          <BarChart3 size={40} className="mx-auto text-v-muted mb-4" />
          <p className="text-v-muted">
            Select an equipment and date range, then click Compute to view the
            waterfall plot.
          </p>
        </div>
      )}
    </div>
  )
}
