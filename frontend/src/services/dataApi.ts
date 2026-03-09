import api from './api'
import type { AxiosProgressEvent } from 'axios'

export interface UploadResponse {
  batch_id: string
  file_type: string
  status: string
  rows_inserted: number
  filename: string | null
}

export interface DataOverview {
  total_batches: number
  total_overall_measurements: number
  total_spectra_measurements: number
  total_waveforms: number
  latest_ingestion: string | null
  batches_by_status: Record<string, number>
}

export interface IngestionLog {
  id: string
  batch_id: string | null
  user_id: string | null
  file_type: string | null
  original_filename: string | null
  file_size_bytes: number | null
  rows_parsed: number | null
  rows_inserted: number | null
  status: string | null
  error_details: string | null
  started_at: string | null
  completed_at: string | null
}

export interface AutoDiscoverResponse {
  status: string
  discovered_equipment: Array<{
    id: string
    name: string
    type: string
    code: string
  }>
  discovered_points_count: number
  ingestion_results: Array<{
    file_type: string
    asset_id: string
    batch_id?: string
    rows_inserted?: number
    status: string
    error?: string
  }>
}

export const dataApi = {
  upload: (assetId: string, file: File) => {
    const formData = new FormData()
    formData.append('file', file)
    return api.post<UploadResponse>(`/data/upload?asset_id=${assetId}`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 600000, // 10 min for large CSV files
    })
  },

  bulkImport: (assetId: string, files: File[]) => {
    const formData = new FormData()
    files.forEach((f) => formData.append('files', f))
    return api.post(`/data/bulk-import?asset_id=${assetId}`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },

  autoDiscoverAndIngest: (
    overallFile: File,
    timeFile: File,
    spectraFile: File,
    onUploadProgress?: (progressEvent: AxiosProgressEvent) => void,
  ) => {
    const formData = new FormData()
    formData.append('overall_file', overallFile)
    formData.append('time_file', timeFile)
    formData.append('spectra_file', spectraFile)
    return api.post<AutoDiscoverResponse>('/data/auto-discover', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 600000, // 10 min for large CSV files
      onUploadProgress,
    })
  },

  overview: () => api.get<DataOverview>('/data/overview'),

  logs: (limit = 50) => api.get<IngestionLog[]>(`/data/logs?limit=${limit}`),

  getDriveEnds: (assetId: string) =>
    api.get<{ drive_ends: string[] }>(`/data/${assetId}/drive-ends`),

  getTimestamps: (assetId: string) =>
    api.get<{ timestamps: string[] }>(`/data/${assetId}/timestamps`),

  getDateRange: (assetId: string) =>
    api.get<{ min_date: string | null; max_date: string | null; total_batches: number }>(
      `/data/${assetId}/date-range`
    ),

  getDailyRms: (assetId: string) =>
    api.get<{ dates: string[]; rms_values: number[] }>(`/data/${assetId}/daily-rms`),

  getWaveformTimestamps: (assetId: string, dataType?: string) => {
    const params = dataType ? `?data_type=${dataType}` : ''
    return api.get<{ timestamps: string[] }>(`/data/${assetId}/waveform-timestamps${params}`)
  },

  deleteBatch: (batchId: string) => api.delete(`/data/batches/${batchId}`),

  bulkDelete: (batchIds: string[]) =>
    api.post<{ deleted: number; requested: number }>('/data/bulk-delete', { batch_ids: batchIds }),
}
