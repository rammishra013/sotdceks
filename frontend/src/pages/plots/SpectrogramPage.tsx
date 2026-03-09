import { useState } from 'react'
import { useQuery, useMutation } from '@tanstack/react-query'
import { equipmentApi, Asset } from '../../services/equipmentApi'
import { dataApi } from '../../services/dataApi'
import { analysisApi } from '../../services/analysisApi'
import type { SpectrogramData } from '../../types/analysis'
import SpectrogramChart from '../../components/charts/SpectrogramChart'
import toast from 'react-hot-toast'
import { Waves, Play, Loader2, Info } from 'lucide-react'

const DATA_TYPES = [
  { value: 'velocity', label: 'Velocity' },
  { value: 'acceleration', label: 'Acceleration' },
  { value: 'envelope', label: 'Envelope' },
]

export default function SpectrogramPage() {
  const [selectedAssetId, setSelectedAssetId] = useState<string>('')
  const [dataType, setDataType] = useState<string>('velocity')
  const [selectedTimestamp, setSelectedTimestamp] = useState<string>('')
  const [result, setResult] = useState<SpectrogramData | null>(null)
  const [windowSize, setWindowSize] = useState<number>(1024)
  const [overlap, setOverlap] = useState<number>(0.75)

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
      analysisApi.spectrogram({
        asset_id: selectedAssetId,
        timestamp: selectedTimestamp,
        data_type: dataType,
        window_size: windowSize || undefined,
        overlap: overlap,
      }),
    onSuccess: ({ data }) => {
      setResult(data)
    },
    onError: (err: any) => {
      toast.error(
        err.response?.data?.detail || err.message || 'Failed to compute Spectrogram'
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
          <Waves size={24} className="text-v-blue" />
          Spectrogram
        </h1>
        <p className="text-sm text-v-muted mt-1">
          View time-frequency power spectral density for a specific measurement
        </p>
      </div>

      {/* Controls */}
      <div className="card">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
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

          {/* Window Size input */}
          <div>
            <label className="block text-sm text-v-muted mb-2">Window Size</label>
            <input
              type="number"
              className="input-field w-full"
              placeholder="1024"
              value={windowSize}
              onChange={(e) => setWindowSize(Number(e.target.value))}
            />
          </div>

          {/* Overlap input */}
          <div>
            <label className="block text-sm text-v-muted mb-2">Overlap</label>
            <input
              type="number"
              className="input-field w-full"
              placeholder="0.75"
              step={0.05}
              min={0}
              max={0.99}
              value={overlap}
              onChange={(e) => setOverlap(Number(e.target.value))}
            />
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
          <SpectrogramChart
            frequencies={result.frequencies}
            times={result.times}
            powerMatrix={result.power_matrix}
          />
        </div>
      )}

      {result && (
        <div className="flex gap-3 p-4 rounded-xl border border-v-blue/15 bg-v-blue/5">
          <Info className="w-4 h-4 text-v-blue mt-0.5 shrink-0" />
          <div className="space-y-2 text-sm">
            <p className="font-semibold text-v-text">How to Read the Spectrogram</p>
            <p className="text-v-muted leading-relaxed">
              The spectrogram shows how the <span className="text-v-text font-medium">frequency content changes over time</span>. X-axis = time, Y-axis = frequency (Hz), colour = power spectral density (dB). <span className="text-v-text font-medium">Bright/warm colours</span> (high dB) indicate strong vibration energy at that frequency and time instant.
            </p>
            <p className="text-v-muted leading-relaxed">
              A <span className="text-v-text font-medium">persistent horizontal bright band</span> at a known fault frequency indicates a stable bearing defect. Intermittent bright bands suggest load variation or transient events. <span className="text-v-text font-medium">Window size</span> controls frequency resolution (larger = finer frequency detail, coarser time resolution). <span className="text-v-text font-medium">Overlap</span> controls time resolution — higher overlap (e.g. 0.75) gives smoother time transitions.
            </p>
          </div>
        </div>
      )}

      {/* Empty state */}
      {!result && !computeMut.isPending && (
        <div className="card text-center py-16">
          <Waves size={40} className="mx-auto text-v-muted mb-4" />
          <p className="text-v-muted">
            Select an equipment and timestamp, then click Compute to view the
            spectrogram.
          </p>
        </div>
      )}
    </div>
  )
}
