import { useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { useQuery, useMutation } from '@tanstack/react-query'
import React from 'react'
import {
  ArrowLeft,
  Activity,
  CheckCircle,
  XCircle,
  Loader2,
  AlertCircle,
  Clock,
  BarChart3,
  Settings,
  GitBranch,
  Gauge,
  FileText,
  Radio,
  TrendingUp,
  FileSearch,
  Info,
} from 'lucide-react'
import toast from 'react-hot-toast'
import { analysisApi } from '../../services/analysisApi'
import { reportApi } from '../../services/reportApi'
import { equipmentApi } from '../../services/equipmentApi'
import type { AnalysisSession } from '../../types/analysis'
import BearingAssessmentCard from '../../components/charts/BearingAssessmentCard'
import HarmonicComparisonChart from '../../components/charts/HarmonicComparisonChart'
import SidebandComparisonChart from '../../components/charts/SidebandComparisonChart'
import KurtogramComparisonChart from '../../components/charts/KurtogramComparisonChart'
import EnvelopeSpectrumChart from '../../components/charts/EnvelopeSpectrumChart'
import WaveformOverlayChart from '../../components/charts/WaveformOverlayChart'
import InsightsCard from '../../components/charts/InsightsCard'

const statusConfig: Record<
  AnalysisSession['status'],
  { label: string; color: string; bgColor: string; icon: React.ReactNode }
> = {
  complete: {
    label: 'Complete',
    color: 'text-v-green',
    bgColor: 'bg-v-green/20 text-v-green',
    icon: <CheckCircle className="w-5 h-5" />,
  },
  running: {
    label: 'Running',
    color: 'text-v-blue',
    bgColor: 'bg-v-blue/20 text-v-blue',
    icon: <Loader2 className="w-5 h-5 animate-spin" />,
  },
  failed: {
    label: 'Failed',
    color: 'text-v-red',
    bgColor: 'bg-v-red/20 text-v-red',
    icon: <XCircle className="w-5 h-5" />,
  },
  pending: {
    label: 'Pending',
    color: 'text-v-muted',
    bgColor: 'bg-v-muted/20 text-v-muted',
    icon: <Clock className="w-5 h-5" />,
  },
}

function ChartDefinition({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="flex gap-3 p-4 rounded-xl border border-v-blue/15 bg-v-blue/5">
      <Info className="w-4 h-4 text-v-blue mt-0.5 shrink-0" />
      <div className="space-y-1 text-sm">
        <p className="font-semibold text-v-text">{title}</p>
        <div className="text-v-muted leading-relaxed">{children}</div>
      </div>
    </div>
  )
}

const CHART_DEFINITIONS = {
  spectrum: {
    title: 'How to Read the Envelope Spectrum',
    body: (
      <>
        The envelope spectrum is computed by high-pass filtering the raw vibration signal (≥ 1 kHz), extracting its amplitude envelope via Hilbert transform, then running an FFT. Bearing defects generate repetitive impact forces that create periodic modulation — visible as{' '}
        <span className="text-v-text font-medium">peaks at the fault frequencies (BPFO, BPFI, BSF, FTF) and their harmonics (2×, 3×, 4×, 5×)</span>.{' '}
        The <span className="text-v-text font-medium">Baseline</span> chart is the quietest historical recording (reference state); the{' '}
        <span className="text-v-text font-medium">Current (Rank 1)</span> chart is the highest-energy recent recording. A growing amplitude at a fault frequency from baseline to current confirms fault development. X markers show where peaks were automatically detected within the fault frequency tolerance band.
      </>
    ),
  },
  waveforms: {
    title: 'How to Read the Waveform Chart',
    body: (
      <>
        The waveform tab shows the raw <span className="text-v-text font-medium">time-domain acceleration signal</span> (g vs time). A healthy bearing produces a relatively smooth, Gaussian-distributed signal with low amplitude. A defective bearing generates{' '}
        <span className="text-v-text font-medium">repetitive impact pulses</span> — visible as sharp spikes or periodic bursts. Compare the{' '}
        <span className="text-v-text font-medium">baseline</span> (minimum energy, reference condition) to the{' '}
        <span className="text-v-text font-medium">current</span> (highest energy recording): increased peak amplitude, new impulsive spikes, or a visually "noisier" pattern all indicate bearing degradation. The time between recurring spike groups can be cross-referenced against 1 / fault_frequency to identify which component is damaged.
      </>
    ),
  },
  harmonics: {
    title: 'How to Read the Harmonic Energy Chart',
    body: (
      <>
        Each bar group shows the envelope spectrum amplitude at successive integer multiples of a fault frequency: <span className="text-v-text font-medium">1× (fundamental), 2×, 3×, 4×, 5×</span>. A random spectral peak may occur once by chance, but a clear{' '}
        <span className="text-v-text font-medium">harmonic series</span> — multiple peaks at equally-spaced intervals — is strong evidence of a real bearing fault. The{' '}
        <span className="text-v-text font-medium">sum of harmonic amplitudes</span> (shown at chart bottom) is used to compute the fault parameter score. Darker bars represent the current recording; lighter bars represent the baseline. Growing harmonic sums over time indicate progressive damage.
      </>
    ),
  },
  sidebands: {
    title: 'How to Read the Sideband Energy Chart',
    body: (
      <>
        Sidebands are frequency components that appear{' '}
        <span className="text-v-text font-medium">symmetrically around each fault harmonic at ±1×RPM, ±2×RPM</span> spacing. They arise from amplitude modulation — the impact force of a bearing defect varies with shaft angle because fault load changes as the defect rotates through the load zone. Sidebands are especially prominent for{' '}
        <span className="text-v-text font-medium">inner race (BPFI)</span> defects, where the fault periodically passes under the load. The chart compares{' '}
        <span className="text-v-text font-medium">baseline vs current sideband energy</span> (average of left + right sideband amplitudes) for each fault harmonic. Increasing sideband energy indicates growing load modulation and fault severity.
      </>
    ),
  },
  kurtogram: {
    title: 'How to Read the Kurtogram',
    body: (
      <>
        The Kurtogram is a <span className="text-v-text font-medium">2D heatmap of kurtosis</span> across frequency band centres (x-axis) and decomposition levels (y-axis). Kurtosis measures how "impulsive" or spiky a signal is — a healthy bearing has kurtosis near 3 (Gaussian), while a defective bearing producing sharp impact pulses has kurtosis significantly above 3.{' '}
        <span className="text-v-text font-medium">High-kurtosis regions</span> (red/warm colours) reveal the optimal frequency band for envelope demodulation. The dashed vertical lines mark the bearing fault frequencies (BPFO, BPFI, BSF, FTF). If a high-kurtosis region coincides with a fault frequency marker, it strongly confirms that fault as the source. Compare the{' '}
        <span className="text-v-text font-medium">Baseline vs Evaluation</span> kurtograms to see where new impulsive activity has emerged.
      </>
    ),
  },
} as const

const TABS = [
  { key: 'overview', label: 'Overview', icon: <Gauge className="w-4 h-4" /> },
  { key: 'insights', label: 'Insights', icon: <FileSearch className="w-4 h-4" /> },
  { key: 'spectrum', label: 'Envelope Spectrum', icon: <Radio className="w-4 h-4" /> },
  { key: 'waveforms', label: 'Waveforms', icon: <TrendingUp className="w-4 h-4" /> },
  { key: 'harmonics', label: 'Harmonics', icon: <BarChart3 className="w-4 h-4" /> },
  { key: 'sidebands', label: 'Sidebands', icon: <GitBranch className="w-4 h-4" /> },
  { key: 'kurtogram', label: 'Kurtogram', icon: <Activity className="w-4 h-4" /> },
  { key: 'config', label: 'Config', icon: <Settings className="w-4 h-4" /> },
] as const

type TabKey = (typeof TABS)[number]['key']

export default function AnalysisResultPage() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const [activeTab, setActiveTab] = useState<TabKey>('overview')

  const {
    data: session,
    isLoading,
    isError,
  } = useQuery({
    queryKey: ['analysis', id],
    queryFn: async () => {
      const res = await analysisApi.get(id!)
      return res.data
    },
    enabled: !!id,
    meta: { onError: () => toast.error('Failed to load analysis details') },
  })

  // Resolve drive-end asset name from asset_id
  const { data: driveEndAsset } = useQuery({
    queryKey: ['asset', session?.asset_id],
    queryFn: () => equipmentApi.get(session!.asset_id).then(r => r.data),
    enabled: !!session?.asset_id,
    staleTime: 5 * 60 * 1000,
  })

  // Resolve parent machine name
  const { data: machineAsset } = useQuery({
    queryKey: ['asset', driveEndAsset?.parent_id],
    queryFn: () => equipmentApi.get(driveEndAsset!.parent_id!).then(r => r.data),
    enabled: !!driveEndAsset?.parent_id,
    staleTime: 5 * 60 * 1000,
  })

  // Bearing assessment (lazy-loaded when tab is active)
  const { data: assessments, isLoading: assessLoading } = useQuery({
    queryKey: ['analysis', id, 'bearing-assessment'],
    queryFn: async () => {
      const res = await analysisApi.bearingAssessment(id!)
      return res.data
    },
    enabled: !!id && session?.status === 'complete',
  })

  // Comparison data (lazy-loaded for harmonics/sidebands/kurtogram tabs)
  const { data: comparison, isLoading: compLoading } = useQuery({
    queryKey: ['analysis', id, 'comparison-data'],
    queryFn: async () => {
      const res = await analysisApi.comparisonData(id!)
      return res.data
    },
    enabled: !!id && session?.status === 'complete' && ['harmonics', 'sidebands', 'kurtogram'].includes(activeTab),
  })

  // Waveform data (lazy-loaded for waveforms tab)
  const { data: waveformData, isLoading: waveformLoading } = useQuery({
    queryKey: ['analysis', id, 'waveform-comparison'],
    queryFn: async () => {
      const res = await analysisApi.waveformComparison(id!)
      return res.data
    },
    enabled: !!id && session?.status === 'complete' && activeTab === 'waveforms',
  })

  // Check for existing reports
  const { data: existingReports, refetch: refetchReports } = useQuery({
    queryKey: ['reports', 'by-session', id],
    queryFn: async () => {
      const res = await reportApi.list({ analysisSessionId: id!, limit: 1 })
      return res.data
    },
    enabled: !!id && session?.status === 'complete',
  })

  const latestReport = existingReports?.reports?.[0]

  const generateMut = useMutation({
    mutationFn: () => reportApi.generate({ analysis_session_id: id! }),
    onSuccess: (res) => {
      toast.success('Report generated successfully')
      refetchReports()
      if (res.data.download_url) {
        window.open(res.data.download_url, '_blank')
      }
    },
    onError: () => toast.error('Failed to generate report'),
  })

  const handleViewReport = () => {
    if (latestReport?.download_url) {
      // Open directly using the URL we already have - no async call needed
      window.open(latestReport.download_url, '_blank')
    } else {
      toast.error('Report download URL not available')
    }
  }

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-32">
        <Loader2 className="w-8 h-8 text-v-blue animate-spin" />
        <span className="ml-3 text-v-muted">Loading analysis details...</span>
      </div>
    )
  }

  if (isError || !session) {
    return (
      <div className="space-y-6">
        <button
          onClick={() => navigate('/analysis/history')}
          className="inline-flex items-center gap-2 text-v-muted hover:text-v-text transition-colors"
        >
          <ArrowLeft className="w-4 h-4" />
          Back to History
        </button>
        <div className="card flex flex-col items-center justify-center py-20 text-center">
          <AlertCircle className="w-12 h-12 text-v-red mb-4" />
          <p className="text-v-text font-medium">Failed to load analysis</p>
          <p className="text-v-muted text-sm mt-1">
            The analysis session could not be found or an error occurred.
          </p>
        </div>
      </div>
    )
  }

  const status = statusConfig[session.status]
  const assessment = assessments?.[0]

  // Build human-readable equipment label: "MachineName › DriveEnd" or just "DriveEnd"
  const equipmentLabel = driveEndAsset
    ? machineAsset
      ? `${machineAsset.name} › ${driveEndAsset.name}`
      : driveEndAsset.name
    : null

  return (
    <div className="space-y-6">
      {/* Back Button */}
      <button
        onClick={() => navigate('/analysis/history')}
        className="inline-flex items-center gap-2 text-v-muted hover:text-v-text transition-colors"
      >
        <ArrowLeft className="w-4 h-4" />
        Back to History
      </button>

      {/* Header */}
      <div className="flex items-start justify-between">
        <div>
          <h1 className="text-2xl font-bold text-v-text flex items-center gap-2">
            <Activity className="w-6 h-6 text-v-blue" />
            Analysis Results
          </h1>
          {equipmentLabel ? (
            <div className="flex items-center gap-2 mt-1.5">
              <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-v-blue/10 border border-v-blue/20 text-v-blue text-sm font-semibold">
                {equipmentLabel}
              </span>
            </div>
          ) : (
            <p className="text-v-muted mt-1 text-sm font-mono">{session.id}</p>
          )}
        </div>
        <div className="flex items-center gap-3">
          {session.status === 'complete' && (
            <>
              {latestReport ? (
                <>
                  {/* View Report Button (Primary) */}
                  <button
                    onClick={handleViewReport}
                    className="btn-primary text-sm flex items-center gap-2"
                  >
                    <FileText className="w-4 h-4" />
                    View Report
                  </button>
                  {/* Regenerate Report Button (Secondary) */}
                  <button
                    onClick={() => generateMut.mutate()}
                    disabled={generateMut.isPending}
                    className="btn-secondary text-sm flex items-center gap-2"
                    title="Generate a new report"
                  >
                    {generateMut.isPending ? (
                      <Loader2 className="w-4 h-4 animate-spin" />
                    ) : (
                      <FileText className="w-4 h-4" />
                    )}
                    {generateMut.isPending ? 'Regenerating...' : 'Regenerate'}
                  </button>
                </>
              ) : (
                /* Generate Report Button (when no report exists) */
                <button
                  onClick={() => generateMut.mutate()}
                  disabled={generateMut.isPending}
                  className="btn-primary text-sm flex items-center gap-2"
                >
                  {generateMut.isPending ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  ) : (
                    <FileText className="w-4 h-4" />
                  )}
                  {generateMut.isPending ? 'Generating...' : 'Generate Report'}
                </button>
              )}
            </>
          )}
          <span
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-sm font-medium ${status.bgColor}`}
          >
            {status.icon}
            {status.label}
          </span>
        </div>
      </div>

      {/* Tabs */}
      {session.status === 'complete' && (
        <div className="flex gap-1 border-b border-v-grid/30 pb-0">
          {TABS.map((tab) => (
            <button
              key={tab.key}
              onClick={() => setActiveTab(tab.key)}
              className={`inline-flex items-center gap-1.5 px-4 py-2.5 text-sm font-medium border-b-2 transition-colors -mb-px ${
                activeTab === tab.key
                  ? 'border-v-blue text-v-blue'
                  : 'border-transparent text-v-muted hover:text-v-text hover:border-v-grid/50'
              }`}
            >
              {tab.icon}
              {tab.label}
            </button>
          ))}
        </div>
      )}

      {/* Tab content */}
      {session.status === 'complete' && (
        <>
          {/* Overview tab */}
          {activeTab === 'overview' && (
            <>
              {assessLoading && (
                <div className="card flex items-center justify-center py-16">
                  <Loader2 className="w-6 h-6 text-v-blue animate-spin" />
                  <span className="ml-3 text-v-muted">Loading assessment...</span>
                </div>
              )}
              {!assessLoading && assessment && <BearingAssessmentCard assessment={assessment} />}
              {!assessLoading && !assessment && (
                <div className="card text-center py-16 text-v-muted">
                  No bearing assessment data available for this session.
                </div>
              )}
            </>
          )}

          {/* Insights tab */}
          {activeTab === 'insights' && (
            <>
              {assessLoading && (
                <div className="card flex items-center justify-center py-16">
                  <Loader2 className="w-6 h-6 text-v-blue animate-spin" />
                  <span className="ml-3 text-v-muted">Loading insights...</span>
                </div>
              )}
              {!assessLoading && assessment?.insights && (
                <InsightsCard insights={assessment.insights} driveEnd={assessment.drive_end || undefined} />
              )}
              {!assessLoading && !assessment?.insights && (
                <div className="card text-center py-16 text-v-muted">
                  No insights data available for this session.
                </div>
              )}
            </>
          )}

          {/* Envelope Spectrum tab */}
          {activeTab === 'spectrum' && (
            <>
              {assessLoading && (
                <div className="card flex items-center justify-center py-16">
                  <Loader2 className="w-6 h-6 text-v-blue animate-spin" />
                  <span className="ml-3 text-v-muted">Loading spectrum data...</span>
                </div>
              )}
              {!assessLoading && assessment && (
                <div className="grid grid-cols-1 gap-4">
                  {assessment.baseline_envelope_spectrum && assessment.fault_freqs_hz && (
                    <EnvelopeSpectrumChart
                      driveEnd={assessment.drive_end || 'Unknown'}
                      label="Baseline (Min)"
                      spectrumData={assessment.baseline_envelope_spectrum}
                      faultFreqsHz={assessment.fault_freqs_hz}
                      detectedPeaks={assessment.baseline_detected_peaks}
                      rmsValue={assessment.baseline_rms}
                      date={assessment.baseline_date}
                    />
                  )}
                  {assessment.eval_envelope_spectrum && assessment.fault_freqs_hz && (
                    <EnvelopeSpectrumChart
                      driveEnd={assessment.drive_end || 'Unknown'}
                      label="Current (Rank 1)"
                      spectrumData={assessment.eval_envelope_spectrum}
                      faultFreqsHz={assessment.fault_freqs_hz}
                      detectedPeaks={assessment.eval_detected_peaks}
                      rmsValue={assessment.eval_rms}
                      date={assessment.eval_date}
                    />
                  )}
                  {!assessment.baseline_envelope_spectrum && !assessment.eval_envelope_spectrum && (
                    <div className="card text-center py-16 text-v-muted">
                      No envelope spectrum data available for this session.
                    </div>
                  )}
                  <ChartDefinition title={CHART_DEFINITIONS.spectrum.title}>
                    {CHART_DEFINITIONS.spectrum.body}
                  </ChartDefinition>
                </div>
              )}
            </>
          )}

          {/* Waveforms tab */}
          {activeTab === 'waveforms' && (
            <>
              {waveformLoading && (
                <div className="card flex items-center justify-center py-16">
                  <Loader2 className="w-6 h-6 text-v-blue animate-spin" />
                  <span className="ml-3 text-v-muted">Loading waveform data...</span>
                </div>
              )}
              {!waveformLoading && waveformData?.baseline_waveform && waveformData?.eval_waveform && (
                <WaveformOverlayChart
                  driveEnd={assessment?.drive_end || 'Unknown'}
                  baselineWaveform={waveformData.baseline_waveform}
                  evalWaveform={waveformData.eval_waveform}
                  samplingRate={waveformData.sampling_rate || 25600}
                  baselineLabel={waveformData.baseline_date ? `Baseline (${waveformData.baseline_date})` : 'Baseline'}
                  evalLabel={waveformData.eval_date ? `Current (${waveformData.eval_date})` : 'Current'}
                />
              )}
              {!waveformLoading && (!waveformData?.baseline_waveform || !waveformData?.eval_waveform) && (
                <div className="card text-center py-16 text-v-muted">
                  <p>No waveform data available for this session.</p>
                  <p className="text-sm mt-2">Waveform comparison requires acceleration time-domain data at both baseline and evaluation dates.</p>
                </div>
              )}
              {!waveformLoading && (
                <ChartDefinition title={CHART_DEFINITIONS.waveforms.title}>
                  {CHART_DEFINITIONS.waveforms.body}
                </ChartDefinition>
              )}
            </>
          )}

          {/* Harmonics tab */}
          {activeTab === 'harmonics' && (
            <>
              {compLoading && (
                <div className="card flex items-center justify-center py-16">
                  <Loader2 className="w-6 h-6 text-v-blue animate-spin" />
                  <span className="ml-3 text-v-muted">Loading comparison data...</span>
                </div>
              )}
              {!compLoading && comparison && (
                <div className="space-y-4">
                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                    {comparison.fault_types.map((ft) => (
                      <HarmonicComparisonChart
                        key={ft}
                        faultCode={ft}
                        harmonics={comparison.harmonics_comparison[ft] || []}
                      />
                    ))}
                  </div>
                  <ChartDefinition title={CHART_DEFINITIONS.harmonics.title}>
                    {CHART_DEFINITIONS.harmonics.body}
                  </ChartDefinition>
                </div>
              )}
            </>
          )}

          {/* Sidebands tab */}
          {activeTab === 'sidebands' && (
            <>
              {compLoading && (
                <div className="card flex items-center justify-center py-16">
                  <Loader2 className="w-6 h-6 text-v-blue animate-spin" />
                  <span className="ml-3 text-v-muted">Loading comparison data...</span>
                </div>
              )}
              {!compLoading && comparison && (
                <div className="space-y-4">
                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                    {comparison.fault_types.map((ft) => (
                      <SidebandComparisonChart
                        key={ft}
                        faultCode={ft}
                        sidebands={comparison.sidebands_comparison[ft] || []}
                      />
                    ))}
                  </div>
                  <ChartDefinition title={CHART_DEFINITIONS.sidebands.title}>
                    {CHART_DEFINITIONS.sidebands.body}
                  </ChartDefinition>
                </div>
              )}
            </>
          )}

          {/* Kurtogram tab */}
          {activeTab ==='kurtogram' && (
            <>
              {compLoading && (
                <div className="card flex items-center justify-center py-16">
                  <Loader2 className="w-6 h-6 text-v-blue animate-spin" />
                  <span className="ml-3 text-v-muted">Loading comparison data...</span>
                </div>
              )}
              {!compLoading && comparison && assessment && (
                <div className="space-y-4">
                  {comparison.fault_types.map((ft) => {
                    const kd = comparison.kurtogram_comparison[ft]
                    return (
                      <KurtogramComparisonChart
                        key={ft}
                        faultCode={ft}
                        baseline={kd?.baseline as never}
                        evaluation={kd?.eval as never}
                        baselineKurtogramFull={assessment.baseline_kurtogram_full || null}
                        evalKurtogramFull={assessment.eval_kurtogram_full || null}
                        faultFreqsHz={assessment.fault_freqs_hz || {}}
                      />
                    )
                  })}
                  <ChartDefinition title={CHART_DEFINITIONS.kurtogram.title}>
                    {CHART_DEFINITIONS.kurtogram.body}
                  </ChartDefinition>
                </div>
              )}
            </>
          )}

          {/* Config tab */}
          {activeTab === 'config' && session.config && (() => {
            const cfg = session.config as Record<string, unknown>
            const bc = cfg.bearing_config as Record<string, number> | null | undefined
            const driveEnds = cfg.drive_ends as string[] | undefined
            const dateFrom = cfg.date_from as string | undefined
            const dateTo = cfg.date_to as string | undefined

            const InfoRow = ({ label, value }: { label: string; value: React.ReactNode }) => (
              <div className="flex items-center justify-between py-2.5 border-b border-v-grid/15 last:border-0">
                <span className="text-sm text-v-muted">{label}</span>
                <span className="text-sm text-v-text font-medium">{value}</span>
              </div>
            )

            return (
              <div className="space-y-4">
                {/* Analysis period */}
                <div className="card">
                  <h3 className="text-sm font-semibold text-v-text flex items-center gap-2 mb-3">
                    <Clock className="w-4 h-4 text-v-blue" />
                    Analysis Period
                  </h3>
                  {equipmentLabel && <InfoRow label="Equipment" value={<span className="font-semibold text-v-blue">{equipmentLabel}</span>} />}
                  <InfoRow label="Analysis Type" value={<span className="capitalize">{session.analysis_type ?? 'Bearing Fault'}</span>} />
                  <InfoRow label="Drive End(s)" value={driveEnds?.join(', ') ?? '—'} />
                  {dateFrom && <InfoRow label="Date From" value={new Date(dateFrom).toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' })} />}
                  {dateTo && <InfoRow label="Date To" value={new Date(dateTo).toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' })} />}
                </div>

                {/* Bearing parameters */}
                {bc && (
                  <div className="card">
                    <h3 className="text-sm font-semibold text-v-text flex items-center gap-2 mb-3">
                      <Settings className="w-4 h-4 text-v-orange" />
                      Bearing Parameters
                    </h3>
                    <InfoRow label="Shaft Speed (RPM)" value={bc.rpm?.toFixed(0) ?? '—'} />
                    <InfoRow
                      label="BPFO — Outer Race Defect"
                      value={<span className="font-mono">{bc.bpfo?.toFixed(4)} × RPM = <span className="text-v-green">{bc.bpfo && bc.rpm ? (bc.bpfo * bc.rpm / 60).toFixed(2) : '—'} Hz</span></span>}
                    />
                    <InfoRow
                      label="BPFI — Inner Race Defect"
                      value={<span className="font-mono">{bc.bpfi?.toFixed(4)} × RPM = <span className="text-v-blue">{bc.bpfi && bc.rpm ? (bc.bpfi * bc.rpm / 60).toFixed(2) : '—'} Hz</span></span>}
                    />
                    <InfoRow
                      label="BSF — Ball Spin Fault"
                      value={<span className="font-mono">{bc.bsf?.toFixed(4)} × RPM = <span className="text-v-orange">{bc.bsf && bc.rpm ? (bc.bsf * bc.rpm / 60).toFixed(2) : '—'} Hz</span></span>}
                    />
                    <InfoRow
                      label="FTF — Cage Defect"
                      value={<span className="font-mono">{bc.ftf?.toFixed(4)} × RPM = <span className="text-v-purple">{bc.ftf && bc.rpm ? (bc.ftf * bc.rpm / 60).toFixed(2) : '—'} Hz</span></span>}
                    />
                  </div>
                )}

                {/* Fault frequency legend */}
                {bc && (
                  <div className="p-4 rounded-xl border border-v-grid/20 bg-v-grid/5">
                    <p className="text-xs font-semibold text-v-muted uppercase tracking-wider mb-2">Fault Frequency Key</p>
                    <div className="flex flex-wrap gap-3">
                      {[
                        { code: 'BPFO', label: 'Outer Race', color: 'text-v-green' },
                        { code: 'BPFI', label: 'Inner Race', color: 'text-v-blue' },
                        { code: 'BSF', label: 'Ball Spin', color: 'text-v-orange' },
                        { code: 'FTF', label: 'Cage Fault', color: 'text-v-purple' },
                      ].map(({ code, label, color }) => (
                        <div key={code} className="flex items-center gap-1.5 text-xs">
                          <span className={`font-semibold font-mono ${color}`}>{code}</span>
                          <span className="text-v-muted">— {label}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )
          })()}
        </>
      )}

      {/* Non-complete status */}
      {session.status !== 'complete' && (
        <div className="card space-y-4">
          <h2 className="text-lg font-semibold text-v-text">Session Info</h2>
          <div className="space-y-2 text-sm">
            <div className="flex justify-between">
              <span className="text-v-muted">Equipment</span>
              <span className="text-v-text font-semibold">
                {equipmentLabel ?? session.asset_id.slice(0, 8) + '…'}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-v-muted">Analysis Type</span>
              <span className="text-v-text">{session.analysis_type ?? '-'}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-v-muted">Status</span>
              <span className={status.color}>{status.label}</span>
            </div>
          </div>
          {session.config && (
            <details className="mt-2">
              <summary className="text-v-muted text-xs cursor-pointer hover:text-v-text transition-colors">
                Show raw config
              </summary>
              <pre className="mt-2 p-3 rounded-lg bg-v-grid/20 text-v-muted text-xs overflow-x-auto">
                {JSON.stringify(session.config, null, 2)}
              </pre>
            </details>
          )}
        </div>
      )}
    </div>
  )
}
