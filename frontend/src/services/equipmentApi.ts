import api from './api'

export interface Asset {
  id: string
  name: string
  asset_type: string
  parent_id: string | null
  organization_id: string | null
  code: string | null
  metadata_: Record<string, any> | null
  created_at: string | null
  children: Asset[]
  sensors: Sensor[]
}

export interface Sensor {
  id: string
  asset_id: string | null
  sensor_type: string | null
  axis: string | null
  unit: string | null
}

export interface BearingConfig {
  bpfo: number
  bpfi: number
  bsf: number
  ftf: number
  run_speed: number
}

export interface EquipmentSummary {
  total_assets: number
  total_plants: number
  total_machines: number
  total_drive_ends: number
  total_sensors: number
}

export const equipmentApi = {
  list: () => api.get<Asset[]>('/equipment/'),

  get: (id: string) => api.get<Asset>(`/equipment/${id}`),

  create: (data: {
    name: string
    asset_type: string
    parent_id?: string | null
    code?: string | null
    metadata?: Record<string, any> | null
    organization_id?: string | null
  }) => api.post<Asset>('/equipment/', data),

  update: (id: string, data: {
    name?: string
    asset_type?: string
    code?: string | null
    metadata?: Record<string, any> | null
  }) => api.put<Asset>(`/equipment/${id}`, data),

  delete: (id: string) => api.delete(`/equipment/${id}`),

  cleanupOrphaned: () => api.post('/equipment/cleanup-orphaned'),

  summary: () => api.get<EquipmentSummary>('/equipment/summary'),

  search: (q: string) =>
    api.get<{ id: string; name: string; asset_type: string; code: string | null }[]>(
      '/equipment/search',
      { params: { q, limit: 10 } }
    ),

  getConfig: (id: string) => api.get<BearingConfig>(`/equipment/${id}/config`),

  updateConfig: (id: string, config: BearingConfig) =>
    api.put(`/equipment/${id}/config`, config),

  createSensor: (assetId: string, data: {
    sensor_type: string
    axis?: string | null
    unit?: string | null
    metadata?: Record<string, any> | null
  }) => api.post<Sensor>(`/equipment/${assetId}/sensors`, data),

  deleteSensor: (assetId: string, sensorId: string) =>
    api.delete(`/equipment/${assetId}/sensors/${sensorId}`),
}
