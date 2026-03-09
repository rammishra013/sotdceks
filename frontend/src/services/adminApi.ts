import api from './api'

export interface AdminUser {
  id: string
  email: string
  full_name: string | null
  phone: string | null
  is_active: boolean
  email_verified: boolean
  roles: string[]
  created_at: string | null
}

export interface AuditLog {
  id: string
  user_id: string | null
  user_email: string | null
  action: string
  entity_type: string | null
  entity_id: string | null
  ip_address: string | null
  timestamp: string | null
  metadata: Record<string, unknown> | null
}

export const adminApi = {
  listUsers: (params?: { limit?: number; offset?: number; search?: string }) =>
    api.get<{ users: AdminUser[]; total: number; limit: number; offset: number }>(
      '/admin/users',
      { params }
    ),

  activateUser: (userId: string) =>
    api.put(`/admin/users/${userId}/activate`),

  deactivateUser: (userId: string) =>
    api.put(`/admin/users/${userId}/deactivate`),

  assignRole: (userId: string, roleName: string) =>
    api.post(`/admin/users/${userId}/roles/${roleName}`),

  removeRole: (userId: string, roleName: string) =>
    api.delete(`/admin/users/${userId}/roles/${roleName}`),

  listRoles: () =>
    api.get<{ id: string; name: string; permissions: string[] }[]>('/admin/roles'),

  listAuditLogs: (params?: {
    limit?: number
    offset?: number
    user_id?: string
    action?: string
    entity_type?: string
    date_from?: string
    date_to?: string
  }) =>
    api.get<{ logs: AuditLog[]; total: number; limit: number; offset: number }>(
      '/admin/audit-logs',
      { params }
    ),

  auditLogStats: (params?: { date_from?: string; date_to?: string }) =>
    api.get<{
      total_events: number
      unique_users: number
      top_action: { action: string; count: number } | null
      failed_actions: number
      suspicious_activity: number
    }>('/admin/audit-logs/stats', { params }),

  systemStats: () =>
    api.get<{
      total_users: number
      active_users: number
      total_analyses: number
      total_reports: number
    }>('/admin/stats'),

  deleteUser: (userId: string) =>
    api.delete<{ message: string }>(`/admin/users/${userId}`),

  createUser: (data: {
    email: string
    password: string
    full_name: string
    phone?: string
    role: string
  }) => api.post<{ id: string; email: string; full_name: string; role: string; message: string }>(
    '/admin/users/create',
    data
  ),
}
