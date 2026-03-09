export interface Report {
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

export interface BearingAssessment {
  drive_end: string
  overall_score: number
  condition_stage: number
  condition_label: string
  parameters: Record<string, { value: number; score: number; weight: number }>
  recommendation: string
}
