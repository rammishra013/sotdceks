export interface AnalysisPreview {
  baseline_date: string | null
  baseline_rms: number | null
  eval_date: string | null
  eval_rms: number | null
  all_dates: { date: string; rms: number }[]
  total_measurements: number
}

export interface AnalysisSession {
  id: string
  asset_id: string
  analysis_type: string | null
  status: 'pending' | 'running' | 'complete' | 'failed'
  algorithm_version: string | null
  config: Record<string, unknown> | null
  created_at: string | null
  completed_at: string | null
}

export interface TimeFftData {
  time_data: number[]
  fft_frequencies: number[]
  fft_amplitudes: number[]
  sampling_rate: number
  unit: string
  data_type: string
}

export interface SpectrogramData {
  frequencies: number[]
  times: number[]
  power_matrix: number[][]
  sampling_rate: number
  unit: string
}

export interface WaterfallData {
  frequencies: number[]
  timestamps: string[]
  amplitudes_matrix: number[][]
  unit: string
}

export interface KurtogramData {
  frequencies: number[]
  bandwidth_labels: string[]
  kurtosis_matrix: number[][]
  sampling_rate: number
}

// Bearing diagnosis types

export interface BearingConfig {
  rpm: number
  bpfo: number
  bpfi: number
  bsf: number
  ftf: number
}

export interface ParameterScore {
  id: string
  name: string
  weightage: number
  baseline_value: number | null
  eval_value: number | null
  variance_pct: number
  severity_level: number
  score: number
  code: string
}

export interface EnvelopeSpectrumData {
  frequencies: number[]
  spectrum: number[]
}

export interface DetectedPeak {
  harmonic: number
  expected_freq: number
  actual_freq: number
  amplitude: number
  within_tolerance: boolean
}

export interface WaveformInfo {
  has_data: boolean
  data_type: string | null
  sampling_rate: number | null
}

export interface WaveformComparisonData {
  baseline_waveform: number[] | null
  eval_waveform: number[] | null
  sampling_rate: number | null
  baseline_date: string | null
  eval_date: string | null
  data_type: string | null
  unit: string | null
}

export interface BearingInsights {
  observations: string
  analysis: string
  recommendations: string
}

export interface BearingAssessment {
  id: string
  drive_end: string | null
  overall_score: number
  condition_stage: number
  condition_label: string
  recommendation: string | null
  parameters: ParameterScore[]
  bearing_config: BearingConfig | null
  baseline_date: string | null
  eval_date: string | null
  baseline_rms: number | null
  eval_rms: number | null
  fault_freqs_hz: Record<string, number> | null
  // Enhanced fields for Phase 5 visualizations
  insights: BearingInsights | null
  baseline_envelope_spectrum: EnvelopeSpectrumData | null
  eval_envelope_spectrum: EnvelopeSpectrumData | null
  baseline_detected_peaks: Record<string, DetectedPeak[]> | null
  eval_detected_peaks: Record<string, DetectedPeak[]> | null
  baseline_waveform_info: WaveformInfo | null
  eval_waveform_info: WaveformInfo | null
  // Full kurtogram data for heatmap visualization
  baseline_kurtogram_full: KurtogramData | null
  eval_kurtogram_full: KurtogramData | null
}

export interface HarmonicDetail {
  harmonic: number
  expected_freq: number
  baseline_actual_freq: number | null
  eval_actual_freq: number | null
  baseline_amplitude: number
  eval_amplitude: number
}

export interface SidebandDetail {
  harmonic: number
  central_freq: number
  baseline_avg_amp: number
  eval_avg_amp: number
}

export interface FaultDiagnosisResult {
  id: string
  fault_code: string
  severity_level: number
  score: number
  recommendation: string | null
  harmonics: HarmonicDetail[]
  sidebands: SidebandDetail[]
  baseline_total_harmonic_energy: number
  eval_total_harmonic_energy: number
  baseline_total_sideband_energy: number
  eval_total_sideband_energy: number
  baseline_kurtogram: Record<string, unknown> | null
  eval_kurtogram: Record<string, unknown> | null
}

export interface ComparisonData {
  fault_types: string[]
  harmonics_comparison: Record<string, HarmonicDetail[]>
  sidebands_comparison: Record<string, SidebandDetail[]>
  kurtogram_comparison: Record<string, { baseline: Record<string, unknown>; eval: Record<string, unknown> }>
  baseline_date: string | null
  eval_date: string | null
}
