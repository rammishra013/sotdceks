import api from './api'

export interface Notification {
  id: string
  type: string | null
  title: string
  message: string | null
  severity: string
  read: boolean
  read_at: string | null
  entity_type: string | null
  entity_id: string | null
  created_at: string | null
}

export const notificationApi = {
  list: (params?: { limit?: number; offset?: number; unread_only?: boolean }) =>
    api.get<Notification[]>('/notifications', { params }),

  unreadCount: () =>
    api.get<{ count: number }>('/notifications/unread-count'),

  markRead: (id: string) =>
    api.put<Notification>(`/notifications/${id}`, { read: true }),

  markAllRead: () =>
    api.put('/notifications/mark-all-read'),

  delete: (id: string) =>
    api.delete(`/notifications/${id}`),
}
