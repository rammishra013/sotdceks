import { useState, useMemo } from 'react'
import { useQuery } from '@tanstack/react-query'
import {
  GitCompareArrows,
  Loader2,
  AlertCircle,
  TrendingUp,
  TrendingDown,
  Minus,
  ArrowRight,
} from 'lucide-react'
import toast from 'react-hot-toast'
import { analysisApi } from '../../services/analysisApi'
import { equipmentApi } from '../../services/equipmentApi'
import type { Asset } from '../../services/equipmentApi'
import type { AnalysisSession } from '../../types/analysis'

interface CompareSessionSummary {
  id: string
  asset_id: string
  analysis_type: string | null
  status: string | null
  created_at: string | null
  drive_end: string | null
  overall_score: number
  condition_stage: number
  condition_label: string
  recommendation: string | null
  baseline_date: string | null
  eval_date: string | null
  baseline_rms: number | null
  eval_rms: number | null
  parameters: {
    id: string
    name: string
    weightage: number
    baseline_value: number | null
    eval_value: number | null
    variance_pct: number
    severity_level: number
    score: number
    code: string
  }[]
  fault_diagnoses: {
    fault_code: string
    severity_level: number
    score: number
    recommendation: string | null
    baseline_total_harmonic_energy: number
    eval_total_harmonic_energy: number
    baseline_total_sideband_energy: number
    eval_total_sideband_energy: number
  }[]
}

interface CompareResult {
  session_a: CompareSessionSummary
  session_b: CompareSessionSummary
}

function formatDate(dateStr: string | null): string {
  if (!dateStr) return '-'
  return new Date(dateStr).toLocaleDateString('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  })
}

function conditionColor(stage: number): string {
  if (stage <= 1) return 'text-v-green'
  if (stage === 2) return 'text-v-yellow'
  if (stage === 3) return 'text-v-orange'
  return 'text-v-red'
}

function conditionBg(stage: number): string {
  if (stage <= 1) return 'bg-v-green/10 border-v-green/30'
  if (stage === 2) return 'bg-v-yellow/10 border-v-yellow/30'
  if (stage === 3) return 'bg-v-orange/10 border-v-orange/30'
  return 'bg-v-red/10 border-v-red/30'
}

function ScoreDelta({ a, b }: { a: number; b: number }) {
  const diff = b - a
  if (Math.abs(diff) < 0.01) return <Minus size={14} className="text-v-muted" />
  if (diff > 0) return <TrendingUp size={14} className="text-v-red" />
  return <TrendingDown size={14} className="text-v-green" />
}

export default function AnalysisComparePage() {
  const [sessionA, setSessionA] = useState('')
  const [sessionB, setSessionB] = useState('')
  const [compareIds, setCompareIds] = useState<{ a: string; b: string } | null>(null)

  // Load analysis history for dropdowns
  const { data: sessions } = useQuery({
    queryKey: ['analysis', 'history'],
    queryFn: () => analysisApi.history().then((r) => r.data),
  })

  const completeSessions = (sessions || []).filter(
    (s: AnalysisSession) => s.status === 'complete'
  )

  // Fetch equipment tree once to resolve UUIDs → readable names
  const { data: equipmentTree } = useQuery({
    queryKey: ['equipment', 'list'],
    queryFn: () => equipmentApi.list().then(r => r.data),
    staleTime: 5 * 60 * 1000,
  })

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

  const resolveEquipmentLabel = (assetId: string): string => {
    const asset = assetMap.get(assetId)
    if (!asset) return assetId.slice(0, 8) + '…'
    const parent = asset.parent_id ? assetMap.get(asset.parent_id) : null
    return parent ? `${parent.name} › ${asset.name}` : asset.name
  }

  // Compare query
  const {
    data: result,
    isLoading,
    isError,
  } = useQuery({
    queryKey: ['analysis', 'compare', compareIds?.a, compareIds?.b],
    queryFn: async () => {
      if (!compareIds) return null
      const res = await analysisApi.compare(compareIds.a, compareIds.b)
      return res.data as CompareResult
    },
    enabled: !!compareIds,
  })

  const handleCompare = () => {
    if (!sessionA || !sessionB) {
      toast.error('Select two sessions to compare')
      return
    }
    if (sessionA === sessionB) {
      toast.error('Select two different sessions')
      return
    }
    setCompareIds({ a: sessionA, b: sessionB })
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-v-text flex items-center gap-2">
          <GitCompareArrows className="w-6 h-6 text-v-purple" />
          Compare Analyses
        </h1>
        <p className="text-sm text-v-muted mt-1">
          Side-by-side comparison of two analysis sessions
        </p>
      </div>

      {/* Session selectors */}
      <div className="card">
        <div className="flex flex-col sm:flex-row items-end gap-4">
          <div className="flex-1 w-full">
            <label className="block text-sm font-medium text-v-text mb-1.5">
              Session A
            </label>
            <select
              value={sessionA}
              onChange={(e) => setSessionA(e.target.value)}
              className="input-field"
            >
              <option value="">Select session...</option>
              {completeSessions.map((s: AnalysisSession) => (
                <option key={s.id} value={s.id}>
                  {formatDate(s.created_at)} — {resolveEquipmentLabel(s.asset_id)}
                </option>
              ))}
            </select>
          </div>

          <div className="hidden sm:flex items-center pb-2">
            <ArrowRight size={20} className="text-v-muted" />
          </div>

          <div className="flex-1 w-full">
            <label className="block text-sm font-medium text-v-text mb-1.5">
              Session B
            </label>
            <select
              value={sessionB}
              onChange={(e) => setSessionB(e.target.value)}
              className="input-field"
            >
              <option value="">Select session...</option>
              {completeSessions.map((s: AnalysisSession) => (
                <option key={s.id} value={s.id}>
                  {formatDate(s.created_at)} — {resolveEquipmentLabel(s.asset_id)}
                </option>
              ))}
            </select>
          </div>

          <button onClick={handleCompare} className="btn-primary whitespace-nowrap">
            Compare
          </button>
        </div>
      </div>

      {/* Loading */}
      {isLoading && (
        <div className="card flex items-center justify-center py-16">
          <Loader2 className="w-8 h-8 text-v-blue animate-spin" />
          <span className="ml-3 text-v-muted">Loading comparison...</span>
        </div>
      )}

      {/* Error */}
      {isError && (
        <div className="card flex flex-col items-center justify-center py-16 text-center">
          <AlertCircle className="w-12 h-12 text-v-red mb-4" />
          <p className="text-v-text font-medium">Failed to load comparison</p>
          <p className="text-v-muted text-sm mt-1">
            One or both sessions may not have bearing assessment data.
          </p>
        </div>
      )}

      {/* Results */}
      {result && (
        <div className="space-y-6">
          {/* Overview cards */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {[
              { label: 'Session A', data: result.session_a },
              { label: 'Session B', data: result.session_b },
            ].map(({ label, data }) => (
              <div
                key={label}
                className={`card border ${conditionBg(data.condition_stage)}`}
              >
                <div className="flex items-center justify-between mb-3">
                  <span className="text-xs font-semibold uppercase tracking-wider text-v-muted">
                    {label}
                  </span>
                  <span className="text-xs font-semibold text-v-blue">{resolveEquipmentLabel(data.asset_id)}</span>
                </div>
                <div className="space-y-2">
                  <div className="flex justify-between">
                    <span className="text-sm text-v-muted">Date</span>
                    <span className="text-sm font-medium text-v-text">
                      {formatDate(data.created_at)}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-sm text-v-muted">Drive End</span>
                    <span className="text-sm font-medium text-v-text">
                      {data.drive_end || '-'}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-sm text-v-muted">Overall Score</span>
                    <span className={`text-sm font-bold ${conditionColor(data.condition_stage)}`}>
                      {data.overall_score.toFixed(2)}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-sm text-v-muted">Condition</span>
                    <span className={`text-sm font-medium ${conditionColor(data.condition_stage)}`}>
                      Stage {data.condition_stage} — {data.condition_label}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-sm text-v-muted">Eval RMS</span>
                    <span className="text-sm font-medium text-v-text">
                      {data.eval_rms?.toFixed(4) ?? '-'}
                    </span>
                  </div>
                </div>
              </div>
            ))}
          </div>

          {/* Parameter comparison table */}
          {result.session_a.parameters.length > 0 && (
            <div className="card overflow-hidden">
              <h2 className="text-lg font-semibold text-v-text mb-4">
                Parameter Comparison
              </h2>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead>
                    <tr className="border-b border-v-grid/30">
                      <th className="px-3 py-2 text-xs font-semibold uppercase text-v-muted">
                        Parameter
                      </th>
                      <th className="px-3 py-2 text-xs font-semibold uppercase text-v-muted text-right">
                        Score A
                      </th>
                      <th className="px-3 py-2 text-xs font-semibold uppercase text-v-muted text-right">
                        Score B
                      </th>
                      <th className="px-3 py-2 text-xs font-semibold uppercase text-v-muted text-center">
                        Trend
                      </th>
                      <th className="px-3 py-2 text-xs font-semibold uppercase text-v-muted text-right">
                        Delta
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-v-grid/20">
                    {result.session_a.parameters.map((pA, idx) => {
                      const pB = result.session_b.parameters[idx]
                      const scoreB = pB?.score ?? 0
                      const delta = scoreB - pA.score
                      return (
                        <tr key={pA.id} className="hover:bg-v-grid/10">
                          <td className="px-3 py-2 text-v-text font-medium">
                            {pA.name || pA.id}
                          </td>
                          <td className="px-3 py-2 text-right text-v-text">
                            {pA.score.toFixed(2)}
                          </td>
                          <td className="px-3 py-2 text-right text-v-text">
                            {scoreB.toFixed(2)}
                          </td>
                          <td className="px-3 py-2 text-center">
                            <ScoreDelta a={pA.score} b={scoreB} />
                          </td>
                          <td
                            className={`px-3 py-2 text-right font-medium ${
                              delta > 0
                                ? 'text-v-red'
                                : delta < 0
                                  ? 'text-v-green'
                                  : 'text-v-muted'
                            }`}
                          >
                            {delta > 0 ? '+' : ''}
                            {delta.toFixed(2)}
                          </td>
                        </tr>
                      )
                    })}
                    {/* Total row */}
                    <tr className="bg-v-grid/10 font-semibold">
                      <td className="px-3 py-2 text-v-text">Overall Score</td>
                      <td className="px-3 py-2 text-right text-v-text">
                        {result.session_a.overall_score.toFixed(2)}
                      </td>
                      <td className="px-3 py-2 text-right text-v-text">
                        {result.session_b.overall_score.toFixed(2)}
                      </td>
                      <td className="px-3 py-2 text-center">
                        <ScoreDelta
                          a={result.session_a.overall_score}
                          b={result.session_b.overall_score}
                        />
                      </td>
                      <td
                        className={`px-3 py-2 text-right ${
                          result.session_b.overall_score - result.session_a.overall_score > 0
                            ? 'text-v-red'
                            : result.session_b.overall_score - result.session_a.overall_score < 0
                              ? 'text-v-green'
                              : 'text-v-muted'
                        }`}
                      >
                        {result.session_b.overall_score - result.session_a.overall_score > 0
                          ? '+'
                          : ''}
                        {(result.session_b.overall_score - result.session_a.overall_score).toFixed(
                          2
                        )}
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Fault diagnosis comparison */}
          {result.session_a.fault_diagnoses.length > 0 && (
            <div className="card overflow-hidden">
              <h2 className="text-lg font-semibold text-v-text mb-4">
                Fault Diagnosis Comparison
              </h2>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead>
                    <tr className="border-b border-v-grid/30">
                      <th className="px-3 py-2 text-xs font-semibold uppercase text-v-muted">
                        Fault
                      </th>
                      <th className="px-3 py-2 text-xs font-semibold uppercase text-v-muted text-right">
                        Score A
                      </th>
                      <th className="px-3 py-2 text-xs font-semibold uppercase text-v-muted text-right">
                        Score B
                      </th>
                      <th className="px-3 py-2 text-xs font-semibold uppercase text-v-muted text-right">
                        Severity A
                      </th>
                      <th className="px-3 py-2 text-xs font-semibold uppercase text-v-muted text-right">
                        Severity B
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-v-grid/20">
                    {result.session_a.fault_diagnoses.map((fA, idx) => {
                      const fB = result.session_b.fault_diagnoses.find(
                        (f) => f.fault_code === fA.fault_code
                      ) || result.session_b.fault_diagnoses[idx]
                      return (
                        <tr key={fA.fault_code} className="hover:bg-v-grid/10">
                          <td className="px-3 py-2 text-v-text font-medium uppercase">
                            {fA.fault_code}
                          </td>
                          <td className="px-3 py-2 text-right text-v-text">
                            {fA.score.toFixed(2)}
                          </td>
                          <td className="px-3 py-2 text-right text-v-text">
                            {fB?.score.toFixed(2) ?? '-'}
                          </td>
                          <td className="px-3 py-2 text-right">
                            <SeverityBadge level={fA.severity_level} />
                          </td>
                          <td className="px-3 py-2 text-right">
                            <SeverityBadge level={fB?.severity_level ?? 0} />
                          </td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Recommendations */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {[
              { label: 'Session A', data: result.session_a },
              { label: 'Session B', data: result.session_b },
            ].map(({ label, data }) => (
              <div key={label} className="card">
                <h3 className="text-sm font-semibold text-v-muted uppercase tracking-wider mb-2">
                  {label} Recommendation
                </h3>
                <p className="text-sm text-v-text">
                  {data.recommendation || 'No recommendation available'}
                </p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Empty state */}
      {!compareIds && !isLoading && (
        <div className="card flex flex-col items-center justify-center py-16 text-center">
          <GitCompareArrows className="w-12 h-12 text-v-muted mb-4" />
          <p className="text-v-text font-medium text-lg">Select two sessions to compare</p>
          <p className="text-v-muted text-sm mt-1">
            Choose completed analysis sessions from the dropdowns above.
          </p>
        </div>
      )}
    </div>
  )
}

function SeverityBadge({ level }: { level: number }) {
  const config: Record<number, { label: string; color: string }> = {
    0: { label: 'Normal', color: 'bg-v-green/20 text-v-green' },
    1: { label: 'Low', color: 'bg-v-blue/20 text-v-blue' },
    2: { label: 'Medium', color: 'bg-v-yellow/20 text-v-yellow' },
    3: { label: 'High', color: 'bg-v-orange/20 text-v-orange' },
    4: { label: 'Critical', color: 'bg-v-red/20 text-v-red' },
  }
  const c = config[level] || config[0]
  return (
    <span
      className={`inline-flex px-2 py-0.5 rounded-full text-xs font-medium ${c.color}`}
    >
      {c.label}
    </span>
  )
}
