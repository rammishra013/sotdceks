import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { equipmentApi, Asset, BearingConfig } from '../services/equipmentApi'
import toast from 'react-hot-toast'
import {
  ChevronRight, ChevronDown, Settings, Trash2,
  Server, Cpu, CircleDot, Gauge, Star, RefreshCw,
} from 'lucide-react'
import { useFavorites } from '../hooks/useFavorites'

const ASSET_TYPE_ICONS: Record<string, React.ReactNode> = {
  location: <Server size={16} className="text-v-blue" />,
  plant: <Server size={16} className="text-v-blue" />,
  area: <Server size={16} className="text-v-purple" />,
  machine: <Cpu size={16} className="text-v-green" />,
  drive_end: <CircleDot size={16} className="text-v-orange" />,
  measurement_channel: <Gauge size={16} className="text-v-cyan" />,
  point: <Gauge size={16} className="text-v-muted" />,
}

// ── Tree Node ─────────────────────────────────────────────────────────────

function AssetNode({
  asset,
  onSelect,
  selectedId,
  isFavorite,
  onToggleFavorite,
}: {
  asset: Asset
  onSelect: (a: Asset) => void
  selectedId: string | null
  isFavorite: (id: string) => boolean
  onToggleFavorite: (id: string) => void
}) {
  const [expanded, setExpanded] = useState(true)
  const hasChildren = asset.children && asset.children.length > 0

  return (
    <div>
      <div
        className={`flex items-center gap-2 px-3 py-2 rounded-lg cursor-pointer hover:bg-v-grid/20 transition-colors ${
          selectedId === asset.id ? 'bg-v-blue/10 border border-v-blue/30' : ''
        }`}
        onClick={() => onSelect(asset)}
      >
        {hasChildren ? (
          <button
            onClick={(e) => { e.stopPropagation(); setExpanded(!expanded) }}
            className="text-v-muted hover:text-v-text"
          >
            {expanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
          </button>
        ) : (
          <span className="w-[14px]" />
        )}
        {ASSET_TYPE_ICONS[asset.asset_type] || <CircleDot size={16} />}
        <span className="text-sm text-v-text flex-1">{asset.name}</span>
        <button
          onClick={(e) => { e.stopPropagation(); onToggleFavorite(asset.id) }}
          className="p-0.5 rounded transition-colors"
          title={isFavorite(asset.id) ? 'Remove from favorites' : 'Add to favorites'}
        >
          <Star
            size={13}
            className={isFavorite(asset.id) ? 'text-v-yellow fill-v-yellow' : 'text-v-grid hover:text-v-yellow'}
          />
        </button>
        {asset.code && (
          <span className="text-xs text-v-muted bg-v-grid/20 px-1.5 py-0.5 rounded">{asset.code}</span>
        )}
      </div>
      {hasChildren && expanded && (
        <div className="ml-6 border-l border-v-grid/30 pl-2">
          {asset.children.map((child) => (
            <AssetNode key={child.id} asset={child} onSelect={onSelect} selectedId={selectedId} isFavorite={isFavorite} onToggleFavorite={onToggleFavorite} />
          ))}
        </div>
      )}
    </div>
  )
}

// ── Bearing Config Panel ──────────────────────────────────────────────────

function BearingConfigPanel({ asset }: { asset: Asset }) {
  const queryClient = useQueryClient()
  const { data: configData } = useQuery({
    queryKey: ['bearing-config', asset.id],
    queryFn: () => equipmentApi.getConfig(asset.id).then((r) => r.data),
  })

  const [form, setForm] = useState<BearingConfig>({
    bpfo: 0, bpfi: 0, bsf: 0, ftf: 0, run_speed: 0,
  })
  const [editing, setEditing] = useState(false)

  const saveMut = useMutation({
    mutationFn: () => equipmentApi.updateConfig(asset.id, form),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['bearing-config', asset.id] })
      toast.success('Bearing config saved')
      setEditing(false)
    },
    onError: (err: any) => toast.error(err.response?.data?.detail || 'Failed to save'),
  })

  const startEdit = () => {
    setForm(configData || { bpfo: 0, bpfi: 0, bsf: 0, ftf: 0, run_speed: 0 })
    setEditing(true)
  }

  const config = configData
  const fields = [
    { key: 'run_speed', label: 'Running Speed (RPM)' },
    { key: 'bpfo', label: 'BPFO (Ball Pass Freq Outer)' },
    { key: 'bpfi', label: 'BPFI (Ball Pass Freq Inner)' },
    { key: 'bsf', label: 'BSF (Ball Spin Freq)' },
    { key: 'ftf', label: 'FTF (Fund Train Freq)' },
  ] as const

  return (
    <div className="card">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-md font-semibold text-v-text flex items-center gap-2">
          <Settings size={16} /> Bearing Configuration
        </h3>
        {!editing && (
          <button onClick={startEdit} className="text-sm text-v-blue hover:underline">
            {config ? 'Edit' : 'Configure'}
          </button>
        )}
      </div>

      {editing ? (
        <form onSubmit={(e) => { e.preventDefault(); saveMut.mutate() }} className="space-y-3">
          {fields.map((f) => (
            <div key={f.key}>
              <label className="block text-xs text-v-muted mb-1">{f.label}</label>
              <input
                type="number"
                step="any"
                className="input-field w-full"
                value={form[f.key]}
                onChange={(e) => setForm({ ...form, [f.key]: parseFloat(e.target.value) || 0 })}
              />
            </div>
          ))}
          <div className="flex gap-3 pt-2">
            <button type="button" onClick={() => setEditing(false)} className="btn-secondary flex-1 text-sm">Cancel</button>
            <button type="submit" className="btn-primary flex-1 text-sm" disabled={saveMut.isPending}>Save</button>
          </div>
        </form>
      ) : config ? (
        <div className="space-y-2">
          {fields.map((f) => (
            <div key={f.key} className="flex justify-between text-sm">
              <span className="text-v-muted">{f.label}</span>
              <span className="text-v-text font-mono">{config[f.key]?.toFixed(2) ?? '—'}</span>
            </div>
          ))}
        </div>
      ) : (
        <p className="text-sm text-v-muted">No bearing configuration set. Click "Configure" to add frequencies.</p>
      )}
    </div>
  )
}

// ── Main Page ─────────────────────────────────────────────────────────────

export default function EquipmentPage() {
  const queryClient = useQueryClient()
  const [selectedAsset, setSelectedAsset] = useState<Asset | null>(null)
  const { isFavorite, toggle: toggleFavorite } = useFavorites()

  const { data: assets, isLoading } = useQuery({
    queryKey: ['equipment'],
    queryFn: () => equipmentApi.list().then((r) => r.data),
  })

  const { data: summary } = useQuery({
    queryKey: ['equipment', 'summary'],
    queryFn: () => equipmentApi.summary().then((r) => r.data),
  })

  const deleteMut = useMutation({
    mutationFn: (id: string) => equipmentApi.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['equipment'] })
      setSelectedAsset(null)
      toast.success('Asset deleted')
    },
    onError: (err: any) => toast.error(err.response?.data?.detail || 'Failed to delete'),
  })

  const cleanupMut = useMutation({
    mutationFn: () => equipmentApi.cleanupOrphaned(),
    onSuccess: async (response: any) => {
      await queryClient.refetchQueries({ queryKey: ['equipment'] })
      await queryClient.refetchQueries({ queryKey: ['data-overview'] })
      toast.success(`Cleaned up ${response.data.cleaned} orphaned equipment`)
    },
    onError: (err: any) => toast.error(err.response?.data?.detail || 'Failed to cleanup'),
  })

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-v-text">Equipment</h1>
          <p className="text-sm text-v-muted mt-1">Manage your equipment hierarchy and bearing configurations</p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => cleanupMut.mutate()}
            disabled={cleanupMut.isPending}
            className="btn-secondary text-sm flex items-center gap-2"
            title="Remove equipment with no data"
          >
            <RefreshCw size={14} className={cleanupMut.isPending ? 'animate-spin' : ''} />
            {cleanupMut.isPending ? 'Syncing...' : 'Sync with Data'}
          </button>
        </div>
      </div>

      {/* Summary Bar */}
      {summary && (
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
          {[
            { label: 'Total', value: summary.total_assets, color: 'text-v-blue' },
            { label: 'Plants', value: summary.total_plants, color: 'text-v-purple' },
            { label: 'Machines', value: summary.total_machines, color: 'text-v-green' },
            { label: 'Drive Ends', value: summary.total_drive_ends, color: 'text-v-orange' },
            { label: 'Sensors', value: summary.total_sensors, color: 'text-v-muted' },
          ].map((s) => (
            <div key={s.label} className="card text-center py-3">
              <p className={`text-xl font-bold ${s.color}`}>{s.value}</p>
              <p className="text-xs text-v-muted">{s.label}</p>
            </div>
          ))}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Tree */}
        <div className="lg:col-span-1 card max-h-[70vh] overflow-y-auto">
          <h2 className="text-md font-semibold text-v-text mb-3">Equipment Tree</h2>
          {isLoading ? (
            <p className="text-sm text-v-muted">Loading...</p>
          ) : assets && assets.length > 0 ? (
            <div className="space-y-1">
              {assets.map((a) => (
                <AssetNode
                  key={a.id}
                  asset={a}
                  onSelect={setSelectedAsset}
                  selectedId={selectedAsset?.id ?? null}
                  isFavorite={isFavorite}
                  onToggleFavorite={toggleFavorite}
                />
              ))}
            </div>
          ) : (
            <div className="text-center py-8">
              <p className="text-sm text-v-muted">No equipment yet. Upload a CSV in Data Management to auto-discover equipment.</p>
            </div>
          )}
        </div>

        {/* Detail Panel */}
        <div className="lg:col-span-2 space-y-4">
          {selectedAsset ? (
            <>
              <div className="card">
                <div className="flex items-start justify-between">
                  <div>
                    <div className="flex items-center gap-2 mb-1">
                      {ASSET_TYPE_ICONS[selectedAsset.asset_type]}
                      <h2 className="text-lg font-semibold text-v-text">{selectedAsset.name}</h2>
                    </div>
                    <p className="text-sm text-v-muted">
                      Type: {selectedAsset.asset_type.replace('_', ' ')} &nbsp;|&nbsp;
                      Code: {selectedAsset.code || '—'}
                    </p>
                  </div>
                  <div className="flex gap-2">
                    <button
                      onClick={() => {
                        if (confirm(`Delete "${selectedAsset.name}"?`)) {
                          deleteMut.mutate(selectedAsset.id)
                        }
                      }}
                      className="text-v-red hover:bg-v-red/10 p-2 rounded-lg transition-colors"
                    >
                      <Trash2 size={16} />
                    </button>
                  </div>
                </div>

                {/* Children summary */}
                {selectedAsset.children.length > 0 && (
                  <div className="mt-4 pt-4 border-t border-v-grid/20">
                    <p className="text-xs text-v-muted mb-2">Children ({selectedAsset.children.length})</p>
                    <div className="flex flex-wrap gap-2">
                      {selectedAsset.children.map((c) => (
                        <button
                          key={c.id}
                          onClick={() => setSelectedAsset(c)}
                          className="text-xs px-2 py-1 rounded bg-v-grid/20 hover:bg-v-grid/30 text-v-text transition-colors"
                        >
                          {c.name}
                        </button>
                      ))}
                    </div>
                  </div>
                )}

                {/* Sensors */}
                {selectedAsset.sensors.length > 0 && (
                  <div className="mt-4 pt-4 border-t border-v-grid/20">
                    <p className="text-xs text-v-muted mb-2">Sensors ({selectedAsset.sensors.length})</p>
                    <div className="space-y-1">
                      {selectedAsset.sensors.map((s) => (
                        <div key={s.id} className="text-sm text-v-text flex items-center gap-2">
                          <Gauge size={12} className="text-v-muted" />
                          {s.sensor_type} {s.axis && `(${s.axis})`} {s.unit && `— ${s.unit}`}
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>

              {/* Bearing config for drive_end type */}
              {(selectedAsset.asset_type === 'drive_end' || selectedAsset.asset_type === 'machine') && (
                <BearingConfigPanel asset={selectedAsset} />
              )}
            </>
          ) : (
            <div className="card text-center py-16">
              <p className="text-v-muted">Select an equipment from the tree to view details</p>
            </div>
          )}
        </div>
      </div>

    </div>
  )
}
