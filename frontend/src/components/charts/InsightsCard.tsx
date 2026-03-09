import type { BearingInsights } from '../../types/analysis'

interface Props {
  insights: BearingInsights
  driveEnd?: string
}

export default function InsightsCard({ insights, driveEnd }: Props) {
  if (!insights) {
    return (
      <div className="card">
        <p className="text-v-muted text-sm">No insights available</p>
      </div>
    )
  }

  const { observations, analysis, recommendations } = insights

  return (
    <div className="space-y-4">
      {/* Observations Section */}
      {observations && (
        <div className="card">
          <div className="flex items-center gap-2 mb-3">
            <div className="h-8 w-8 rounded-full bg-v-blue/10 flex items-center justify-center">
              <span className="text-v-blue font-semibold text-sm">1</span>
            </div>
            <h3 className="text-base font-semibold text-v-text">
              Observations{driveEnd ? ` - ${driveEnd}` : ''}
            </h3>
          </div>
          <div className="text-sm text-v-text leading-relaxed whitespace-pre-line pl-10">
            {observations}
          </div>
        </div>
      )}

      {/* Analysis Section */}
      {analysis && (
        <div className="card">
          <div className="flex items-center gap-2 mb-3">
            <div className="h-8 w-8 rounded-full bg-v-purple/10 flex items-center justify-center">
              <span className="text-v-purple font-semibold text-sm">2</span>
            </div>
            <h3 className="text-base font-semibold text-v-text">Analysis</h3>
          </div>
          <div className="text-sm text-v-text leading-relaxed whitespace-pre-line pl-10">
            {analysis}
          </div>
        </div>
      )}

      {/* Recommendations Section */}
      {recommendations && (
        <div className="card">
          <div className="flex items-center gap-2 mb-3">
            <div className="h-8 w-8 rounded-full bg-v-orange/10 flex items-center justify-center">
              <span className="text-v-orange font-semibold text-sm">3</span>
            </div>
            <h3 className="text-base font-semibold text-v-text">Recommendations</h3>
          </div>
          <div className="text-sm text-v-text leading-relaxed whitespace-pre-line pl-10">
            {recommendations}
          </div>
        </div>
      )}
    </div>
  )
}
