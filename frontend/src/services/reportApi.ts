import api from './api'

export interface ReportResponse {
  id: string
  analysis_session_id: string | null
  format: string | null
  status: string | null
  download_url: string | null
  file_size_bytes: number | null
  created_at: string | null
  equipment_name: string | null
  drive_end: string | null
  condition_stage: number | null
  condition_label: string | null
  overall_score: number | null
  analysis_date: string | null
}

export interface ReportsListResponse {
  reports: ReportResponse[]
  total: number
}

export const reportApi = {
  generate: (data: { analysis_session_id: string; format?: string }) =>
    api.post<ReportResponse>('/reports/generate', data),

  list: (params?: { analysisSessionId?: string; limit?: number; offset?: number }) => {
    const p = new URLSearchParams()
    if (params?.analysisSessionId) p.set('analysis_session_id', params.analysisSessionId)
    if (params?.limit) p.set('limit', String(params.limit))
    if (params?.offset) p.set('offset', String(params.offset))
    const qs = p.toString()
    return api.get<ReportsListResponse>(`/reports/${qs ? `?${qs}` : ''}`)
  },

  get: (id: string) => api.get<ReportResponse>(`/reports/${id}`),

  delete: (id: string) => api.delete(`/reports/${id}`),

  download: (id: string, format: string = 'pdf') =>
    api.get<{ download_url: string }>(`/reports/${id}/download/${format}`),

  status: (id: string) =>
    api.get<{ id: string; status: string }>(`/reports/${id}/status`),
}
