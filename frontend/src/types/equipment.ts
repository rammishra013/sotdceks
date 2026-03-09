export interface Asset {
  id: string
  name: string
  asset_type: string
  parent_id: string | null
  code: string | null
  metadata: Record<string, unknown> | null
  children: Asset[]
  created_at: string
}

export interface Sensor {
  id: string
  asset_id: string
  sensor_type: string
  axis: string
  unit: string
}

export interface BearingConfig {
  bpfo: number
  bpfi: number
  bsf: number
  ftf: number
  run_speed: number
}
