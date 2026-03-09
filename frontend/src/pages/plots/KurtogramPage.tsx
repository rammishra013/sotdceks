import { useState } from 'react'
import { useQuery, useMutation } from '@tanstack/react-query'
import { equipmentApi, Asset } from '../../services/equipmentApi'
import { dataApi } from '../../services/dataApi'
import { analysisApi } from '../../services/analysisApi'
import type { KurtogramData } from '../../types/analysis'
import KurtogramChart from '../../components/charts/KurtogramChart'
import toast from 'react-hot-toast'
import { Activity, Play, Loader2, Info } from 'lucide-react'

const DATA_TYPES = [
  { value: 'velocity', label: 'Velocity' },
  { value: 'acceleration', label: 'Acceleration' },
  { value: 'envelope', label: 'Envelope' },
]

export default function KurtogramPage() {
  const [selectedAssetId, setSelectedAssetId] = useState<string>('')
  const [dataType, setDataType] = useState<string>('velocity')
  const [selectedTimestamp, setSelectedTimestamp] = useState<string>('')
  const [result, setResult] = useState<KurtogramData | null>(null)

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

  const { data: timestampsData, isLoading: timestampsLoading } = useQuery({
    queryKey: ['waveform-timestamps', selectedAssetId, dataType],
    queryFn: () => dataApi.getWaveformTimestamps(selectedAssetId, dataType).then((r) => r.data),
    enabled: !!selectedAssetId,
  })

  const timestamps = timestampsData?.timestamps ?? []

  const computeMut = useMutation({
    mutationFn: () =>
      analysisApi.kurtogram({
        asset_id: selectedAssetId,
        timestamp: selectedTimestamp,
        data_type: dataType,
      }),
    onSuccess: ({ data }) => {
      setResult(data)
    },
    onError: (err: any) => {
      toast.error(
        err.response?.data?.detail || err.message || 'Failed to compute Kurtogram'
      )
    },
  })

  const handleAssetChange = (assetId: string) => {
    setSelectedAssetId(assetId)
    setSelectedTimestamp('')
    setResult(null)
  }

  const handleCompute = () => {
    if (!selectedAssetId) {
      toast.error('Please select an equipment')
      return
    }
    if (!selectedTimestamp) {
      toast.error('Please select a timestamp')
      return
    }
    computeMut.mutate()
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-v-text flex items-center gap-2">
          <Activity size={24} className="text-v-blue" />
          Kurtogram
        </h1>
        <p className="text-sm text-v-muted mt-1">
          Spectral kurtosis map for detecting impulsive bearing faults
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
                setSelectedTimestamp('')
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

          {/* Timestamp selector */}
          <div>
            <label className="block text-sm text-v-muted mb-2">Timestamp</label>
            <select
              className="input-field w-full"
              value={selectedTimestamp}
              onChange={(e) => setSelectedTimestamp(e.target.value)}
              disabled={!selectedAssetId || timestampsLoading}
            >
              <option value="">
                {timestampsLoading
                  ? 'Loading...'
                  : !selectedAssetId
                    ? '-- Select equipment first --'
                    : timestamps.length === 0
                      ? '-- No timestamps available --'
                      : '-- Select timestamp --'}
              </option>
              {timestamps.map((ts) => (
                <option key={ts} value={ts}>
                  {new Date(ts).toLocaleString()}
                </option>
              ))}
            </select>
          </div>

          {/* Compute button */}
          <div className="flex items-end">
            <button
              onClick={handleCompute}
              disabled={
                !selectedAssetId || !selectedTimestamp || computeMut.isPending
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
          <KurtogramChart
            frequencies={result.frequencies}
            bandwidthLabels={result.bandwidth_labels}
            kurtosisMatrix={result.kurtosis_matrix}
            samplingRate={result.sampling_rate}
          />
        </div>
      )}

      {/* Definition */}
      {result && (
        <div className="flex gap-3 p-4 rounded-xl border border-v-blue/15 bg-v-blue/5">
          <Info className="w-4 h-4 text-v-blue mt-0.5 shrink-0" />
          <div className="space-y-2 text-sm">
            <p className="font-semibold text-v-text">How to Read the Kurtogram</p>
            <p className="text-v-muted leading-relaxed">
              The Kurtogram is a <span className="text-v-text font-medium">2D map of spectral kurtosis</span> across frequency band centres (x-axis) and decomposition levels (y-axis). Kurtosis measures signal "impulsiveness" — a healthy bearing has kurtosis ≈ 3 (Gaussian), while a defective bearing generating sharp impact pulses shows kurtosis much higher than 3.
            </p>
            <p className="text-v-muted leading-relaxed">
              The <span className="text-v-text font-medium">× marker</span> shows the location of maximum kurtosis — this is the <span className="text-v-text font-medium">optimal frequency band for demodulation</span> (envelope analysis). Use that centre frequency and bandwidth level to design the optimal bandpass filter. The "Hot" colorscale goes from dark (low kurtosis / healthy) to bright yellow/white (high kurtosis / impulsive / faulty).
            </p>
          </div>
        </div>
      )}

      {/* Info card */}
      {result && (
        <div className="card">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <p className="text-sm text-v-muted">Sampling Rate</p>
              <p className="text-v-text font-medium">{result.sampling_rate} Hz</p>
            </div>
            <div>
              <p className="text-sm text-v-muted">Bandwidth Levels</p>
              <p className="text-v-text font-medium">{result.bandwidth_labels.length}</p>
            </div>
            <div>
              <p className="text-sm text-v-muted">Frequency Range</p>
              <p className="text-v-text font-medium">
                0 - {Math.max(...result.frequencies).toFixed(0)} Hz
              </p>
            </div>
          </div>
        </div>
      )}

      {/* Empty state */}
      {!result && !computeMut.isPending && (
        <div className="card text-center py-16">
          <Activity size={40} className="mx-auto text-v-muted mb-4" />
          <p className="text-v-muted">
            Select an equipment and timestamp, then click Compute to view the
            kurtogram analysis.
          </p>
        </div>
      )}
    </div>
  )
}
