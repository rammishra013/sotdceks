import api from './api'

export interface NotificationPrefs {
  analysis_complete: boolean
  report_generated: boolean
  data_upload: boolean
  security_alerts: boolean
}

export interface UserPreferences {
  theme: string
  unit_hz: boolean
  session_timeout_minutes: number
  notifications: NotificationPrefs
}

export const preferencesApi = {
  get: () => api.get<UserPreferences>('/preferences'),
  update: (data: UserPreferences) => api.put<UserPreferences>('/preferences', data),
}
