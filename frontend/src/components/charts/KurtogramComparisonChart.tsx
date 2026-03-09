import KurtogramHeatmap from './KurtogramHeatmap'

interface KurtogramEntry {
  target_freq: number
  closest_freq: number
  max_kurtosis: number
  optimal_level: number
  optimal_bandwidth: string
  kurtosis_values: number[]
}

interface KurtogramFullData {
  frequencies: number[]
  bandwidth_labels: string[]
  kurtosis_matrix: number[][]
}

interface Props {
  faultCode: string
  baseline: KurtogramEntry | null
  evaluation: KurtogramEntry | null
  baselineKurtogramFull?: KurtogramFullData | null
  evalKurtogramFull?: KurtogramFullData | null
  faultFreqsHz?: Record<string, number>
}

function levelColor(kurtosis: number): string {
  if (kurtosis > 10) return 'text-v-red'
  if (kurtosis > 5) return 'text-v-orange'
  if (kurtosis > 3.5) return 'text-v-yellow'
  return 'text-v-green'
}

export default function KurtogramComparisonChart({
  faultCode,
  baseline,
  evaluation,
  baselineKurtogramFull,
  evalKurtogramFull,
  faultFreqsHz = {},
}: Props) {
  if (!baseline && !evaluation) return null

  const hasVisualization =
    (baselineKurtogramFull?.kurtosis_matrix && baselineKurtogramFull.kurtosis_matrix.length > 0) ||
    (evalKurtogramFull?.kurtosis_matrix && evalKurtogramFull.kurtosis_matrix.length > 0)

  return (
    <div className="space-y-4">
      {/* Numeric Values Card */}
      <div className="card space-y-3">
        <h3 className="text-sm font-semibold text-v-text">{faultCode} — Kurtogram at Fault Frequency</h3>

        <div className="grid grid-cols-2 gap-4">
          {/* Baseline */}
          <div className="p-3 rounded-lg bg-v-grid/10">
            <div className="text-xs text-v-green font-semibold uppercase tracking-wider mb-2">Baseline</div>
            {baseline ? (
              <div className="space-y-1 text-sm">
                <div className="flex justify-between">
                  <span className="text-v-muted">Target Freq</span>
                  <span className="text-v-text font-mono">{baseline.target_freq.toFixed(2)} Hz</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-v-muted">Max Kurtosis</span>
                  <span className={`font-mono font-bold ${levelColor(baseline.max_kurtosis)}`}>
                    {baseline.max_kurtosis.toFixed(4)}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-v-muted">Optimal Level</span>
                  <span className="text-v-text font-mono">{baseline.optimal_level}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-v-muted">Bandwidth</span>
                  <span className="text-v-text font-mono">{baseline.optimal_bandwidth}</span>
                </div>
              </div>
            ) : (
              <span className="text-v-muted text-sm">N/A</span>
            )}
          </div>

          {/* Evaluation */}
          <div className="p-3 rounded-lg bg-v-grid/10">
            <div className="text-xs text-v-red font-semibold uppercase tracking-wider mb-2">Evaluation</div>
            {evaluation ? (
              <div className="space-y-1 text-sm">
                <div className="flex justify-between">
                  <span className="text-v-muted">Target Freq</span>
                  <span className="text-v-text font-mono">{evaluation.target_freq.toFixed(2)} Hz</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-v-muted">Max Kurtosis</span>
                  <span className={`font-mono font-bold ${levelColor(evaluation.max_kurtosis)}`}>
                    {evaluation.max_kurtosis.toFixed(4)}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-v-muted">Optimal Level</span>
                  <span className="text-v-text font-mono">{evaluation.optimal_level}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-v-muted">Bandwidth</span>
                  <span className="text-v-text font-mono">{evaluation.optimal_bandwidth}</span>
                </div>
              </div>
            ) : (
              <span className="text-v-muted text-sm">N/A</span>
            )}
          </div>
        </div>
      </div>

      {/* Visual Heatmaps */}
      {hasVisualization && (
        <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
          {baselineKurtogramFull?.kurtosis_matrix && baselineKurtogramFull.kurtosis_matrix.length > 0 && (
            <KurtogramHeatmap
              frequencies={baselineKurtogramFull.frequencies}
              bandwidthLabels={baselineKurtogramFull.bandwidth_labels}
              kurtosisMatrix={baselineKurtogramFull.kurtosis_matrix}
              faultFreqsHz={faultFreqsHz}
              label="Baseline"
              driveEnd={faultCode}
            />
          )}
          {evalKurtogramFull?.kurtosis_matrix && evalKurtogramFull.kurtosis_matrix.length > 0 && (
            <KurtogramHeatmap
              frequencies={evalKurtogramFull.frequencies}
              bandwidthLabels={evalKurtogramFull.bandwidth_labels}
              kurtosisMatrix={evalKurtogramFull.kurtosis_matrix}
              faultFreqsHz={faultFreqsHz}
              label="Current"
              driveEnd={faultCode}
            />
          )}
        </div>
      )}
    </div>
  )
}
