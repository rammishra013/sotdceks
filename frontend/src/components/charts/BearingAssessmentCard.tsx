import { Activity, Calendar, Gauge } from 'lucide-react'
import type { BearingAssessment } from '../../types/analysis'
import ConditionStageBadge from './ConditionStageBadge'

interface Props {
  assessment: BearingAssessment
}

function severityColor(level: number): string {
  if (level === 0) return 'text-v-muted'
  if (level === 1) return 'text-v-green'
  if (level === 2) return 'text-v-yellow'
  if (level === 3) return 'text-v-orange'
  return 'text-v-red'
}

function scoreBarColor(stage: number): string {
  if (stage === 1) return 'bg-v-green'
  if (stage === 2) return 'bg-v-yellow'
  if (stage === 3) return 'bg-v-orange'
  return 'bg-v-red'
}

export default function BearingAssessmentCard({ assessment }: Props) {
  const maxScore = 100
  const pct = Math.min((assessment.overall_score / maxScore) * 100, 100)

  return (
    <div className="space-y-6">
      {/* Condition overview */}
      <div className="card space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold text-v-text flex items-center gap-2">
            <Gauge className="w-5 h-5 text-v-muted" />
            Condition Assessment
          </h2>
          <ConditionStageBadge stage={assessment.condition_stage} label={assessment.condition_label} size="lg" />
        </div>

        {/* Score bar */}
        <div className="space-y-2">
          <div className="flex justify-between text-sm">
            <span className="text-v-muted">Overall Score</span>
            <span className="text-v-text font-bold">{assessment.overall_score.toFixed(1)} / {maxScore}</span>
          </div>
          <div className="w-full h-3 rounded-full bg-v-grid/30 overflow-hidden">
            <div
              className={`h-full rounded-full transition-all duration-500 ${scoreBarColor(assessment.condition_stage)}`}
              style={{ width: `${pct}%` }}
            />
          </div>
        </div>

        {/* Dates */}
        <div className="grid grid-cols-2 gap-4 pt-2">
          <div className="flex items-center gap-2">
            <Calendar className="w-4 h-4 text-v-green" />
            <div>
              <div className="text-xs text-v-muted">Baseline (Best)</div>
              <div className="text-sm text-v-text font-medium">
                {assessment.baseline_date || '-'}
                {assessment.baseline_rms != null && (
                  <span className="text-v-muted ml-1">(RMS: {assessment.baseline_rms.toFixed(4)})</span>
                )}
              </div>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <Calendar className="w-4 h-4 text-v-red" />
            <div>
              <div className="text-xs text-v-muted">Evaluation (Worst)</div>
              <div className="text-sm text-v-text font-medium">
                {assessment.eval_date || '-'}
                {assessment.eval_rms != null && (
                  <span className="text-v-muted ml-1">(RMS: {assessment.eval_rms.toFixed(4)})</span>
                )}
              </div>
            </div>
          </div>
        </div>

        {/* Recommendation */}
        {assessment.recommendation && (
          <div className="p-3 rounded-lg bg-v-blue/10 border border-v-blue/20">
            <div className="text-xs font-semibold text-v-blue uppercase tracking-wider mb-1">Recommendation</div>
            <p className="text-sm text-v-text">{assessment.recommendation}</p>
          </div>
        )}

        {/* Fault frequencies */}
        {assessment.fault_freqs_hz && (
          <div className="pt-2">
            <div className="text-xs text-v-muted uppercase tracking-wider mb-2">Fault Frequencies (Hz)</div>
            <div className="flex flex-wrap gap-2">
              {Object.entries(assessment.fault_freqs_hz).map(([key, val]) => (
                <span key={key} className="px-2.5 py-1 rounded-md text-xs font-mono bg-v-grid/20 text-v-muted">
                  {key}: {val.toFixed(2)} Hz
                </span>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Parameters table */}
      <div className="card space-y-4">
        <h2 className="text-lg font-semibold text-v-text flex items-center gap-2">
          <Activity className="w-5 h-5 text-v-muted" />
          Parameters (A–J)
        </h2>

        <div className="overflow-x-auto">
          <table className="w-full text-left">
            <thead>
              <tr className="border-b border-v-grid/30">
                <th className="px-3 py-2 text-xs font-semibold uppercase tracking-wider text-v-muted">ID</th>
                <th className="px-3 py-2 text-xs font-semibold uppercase tracking-wider text-v-muted">Parameter</th>
                <th className="px-3 py-2 text-xs font-semibold uppercase tracking-wider text-v-muted text-right">Weight</th>
                <th className="px-3 py-2 text-xs font-semibold uppercase tracking-wider text-v-muted text-right">Baseline</th>
                <th className="px-3 py-2 text-xs font-semibold uppercase tracking-wider text-v-muted text-right">Eval</th>
                <th className="px-3 py-2 text-xs font-semibold uppercase tracking-wider text-v-muted text-right">Variance %</th>
                <th className="px-3 py-2 text-xs font-semibold uppercase tracking-wider text-v-muted text-right">Level</th>
                <th className="px-3 py-2 text-xs font-semibold uppercase tracking-wider text-v-muted text-right">Score</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-v-grid/20">
              {assessment.parameters.map((p) => (
                <tr key={p.id} className="hover:bg-v-grid/10">
                  <td className="px-3 py-2 text-sm font-bold text-v-blue">{p.id}</td>
                  <td className="px-3 py-2 text-sm text-v-text">{p.name}</td>
                  <td className="px-3 py-2 text-sm text-v-muted text-right">{p.weightage}%</td>
                  <td className="px-3 py-2 text-sm text-v-muted text-right font-mono">
                    {p.baseline_value != null ? p.baseline_value.toFixed(4) : '-'}
                  </td>
                  <td className="px-3 py-2 text-sm text-v-muted text-right font-mono">
                    {p.eval_value != null ? p.eval_value.toFixed(4) : '-'}
                  </td>
                  <td className={`px-3 py-2 text-sm text-right font-mono ${severityColor(p.severity_level)}`}>
                    {p.variance_pct.toFixed(1)}%
                  </td>
                  <td className={`px-3 py-2 text-sm text-right font-bold ${severityColor(p.severity_level)}`}>
                    {p.severity_level}
                  </td>
                  <td className="px-3 py-2 text-sm text-v-text text-right font-bold">{p.score}</td>
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr className="border-t border-v-grid/30">
                <td colSpan={7} className="px-3 py-2 text-sm font-bold text-v-text text-right">
                  Total Score
                </td>
                <td className="px-3 py-2 text-sm font-bold text-v-blue text-right">
                  {assessment.overall_score.toFixed(1)}
                </td>
              </tr>
            </tfoot>
          </table>
        </div>
      </div>
    </div>
  )
}
