import api from './api'
import type {
  AnalysisPreview,
  AnalysisSession,
  BearingAssessment,
  BearingConfig,
  ComparisonData,
  FaultDiagnosisResult,
  TimeFftData,
  SpectrogramData,
  WaterfallData,
  KurtogramData,
  WaveformComparisonData,
} from '../types/analysis'

export const analysisApi = {
  preview: (data: {
    asset_id: string
    drive_ends: string[]
    date_from: string
    date_to: string
  }) => api.post<AnalysisPreview>('/analysis/preview', data),

  run: (data: {
    asset_id: string
    drive_ends: string[]
    date_from: string
    date_to: string
    analysis_type?: string
    bearing_config?: BearingConfig
    config?: Record<string, unknown>
  }) => api.post<AnalysisSession>('/analysis/run', data),

  history: (params?: { limit?: number; offset?: number; status?: string }) => {
    const p = new URLSearchParams()
    if (params?.limit) p.set('limit', String(params.limit))
    if (params?.offset) p.set('offset', String(params.offset))
    if (params?.status) p.set('status', params.status)
    const qs = p.toString()
    return api.get<AnalysisSession[]>(`/analysis/history${qs ? `?${qs}` : ''}`)
  },

  delete: (id: string) => api.delete(`/analysis/${id}`),

  get: (id: string) => api.get<AnalysisSession>(`/analysis/${id}`),

  status: (id: string) =>
    api.get<{ id: string; status: string; progress: number | null }>(
      `/analysis/${id}/status`
    ),

  timeFft: (data: {
    asset_id: string
    timestamp: string
    data_type?: string
  }) => api.post<TimeFftData>('/analysis/time-fft', data),

  spectrogram: (data: {
    asset_id: string
    timestamp: string
    data_type?: string
    window_size?: number
    overlap?: number
  }) => api.post<SpectrogramData>('/analysis/spectrogram', data),

  waterfall2d: (data: {
    asset_id: string
    date_from: string
    date_to: string
    data_type?: string
    max_freq?: number
  }) => api.post<WaterfallData>('/analysis/waterfall-2d', data),

  waterfall3d: (data: {
    asset_id: string
    date_from: string
    date_to: string
    data_type?: string
    max_freq?: number
  }) => api.post<WaterfallData>('/analysis/waterfall-3d', data),

  kurtogram: (data: {
    asset_id: string
    timestamp: string
    data_type?: string
  }) => api.post<KurtogramData>('/analysis/kurtogram', data),

  // Bearing diagnosis result endpoints
  bearingAssessment: (id: string) =>
    api.get<BearingAssessment[]>(`/analysis/${id}/bearing-assessment`),

  faultDiagnosis: (id: string) =>
    api.get<FaultDiagnosisResult[]>(`/analysis/${id}/fault-diagnosis`),

  comparisonData: (id: string) =>
    api.get<ComparisonData>(`/analysis/${id}/comparison-data`),

  waveformComparison: (id: string) =>
    api.get<WaveformComparisonData>(`/analysis/${id}/waveform-comparison`),

  compare: (sessionIdA: string, sessionIdB: string) =>
    api.post('/analysis/compare', {
      session_id_a: sessionIdA,
      session_id_b: sessionIdB,
    }),

  exportCsv: (id: string) =>
    api.get(`/analysis/${id}/export-csv`, { responseType: 'blob' }),

  batchRun: (sessions: {
    asset_id: string
    drive_ends: string[]
    date_from: string
    date_to: string
    analysis_type?: string
    bearing_config?: BearingConfig
  }[]) => api.post<AnalysisSession[]>('/analysis/batch-run', sessions),
}
