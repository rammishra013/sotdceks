import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import {
  Bell,
  CheckCheck,
  Trash2,
  AlertCircle,
  CheckCircle,
  Info,
  AlertTriangle,
  Loader2,
} from 'lucide-react'
import toast from 'react-hot-toast'
import { notificationApi, type Notification } from '../services/notificationApi'

const severityIcons: Record<string, React.ReactNode> = {
  info: <Info size={16} className="text-v-blue" />,
  success: <CheckCircle size={16} className="text-v-green" />,
  warning: <AlertTriangle size={16} className="text-v-orange" />,
  error: <AlertCircle size={16} className="text-v-red" />,
}

const severityBg: Record<string, string> = {
  info: 'bg-v-blue/10',
  success: 'bg-v-green/10',
  warning: 'bg-v-orange/10',
  error: 'bg-v-red/10',
}

function timeAgo(dateStr: string | null) {
  if (!dateStr) return ''
  const diff = Date.now() - new Date(dateStr).getTime()
  const mins = Math.floor(diff / 60000)
  if (mins < 1) return 'Just now'
  if (mins < 60) return `${mins}m ago`
  const hours = Math.floor(mins / 60)
  if (hours < 24) return `${hours}h ago`
  const days = Math.floor(hours / 24)
  if (days < 30) return `${days}d ago`
  return new Date(dateStr).toLocaleDateString()
}

export default function NotificationsPage() {
  const queryClient = useQueryClient()

  const {
    data: notifications,
    isLoading,
    isError,
  } = useQuery({
    queryKey: ['notifications'],
    queryFn: () => notificationApi.list({ limit: 100 }).then((r) => r.data),
  })

  const markReadMut = useMutation({
    mutationFn: (id: string) => notificationApi.markRead(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['notifications'] })
    },
  })

  const markAllReadMut = useMutation({
    mutationFn: () => notificationApi.markAllRead(),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['notifications'] })
      toast.success('All notifications marked as read')
    },
  })

  const deleteMut = useMutation({
    mutationFn: (id: string) => notificationApi.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['notifications'] })
    },
  })

  const unreadCount = (notifications || []).filter((n: Notification) => !n.read).length

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-v-text flex items-center gap-2">
            <Bell className="w-6 h-6 text-v-blue" />
            Notifications
          </h1>
          <p className="text-sm text-v-muted mt-1">
            {unreadCount > 0 ? `${unreadCount} unread` : 'All caught up'}
          </p>
        </div>
        {unreadCount > 0 && (
          <button
            onClick={() => markAllReadMut.mutate()}
            disabled={markAllReadMut.isPending}
            className="btn-secondary text-sm flex items-center gap-2"
          >
            <CheckCheck size={14} />
            Mark all read
          </button>
        )}
      </div>

      {isLoading && (
        <div className="card flex items-center justify-center py-16">
          <Loader2 className="w-8 h-8 text-v-blue animate-spin" />
        </div>
      )}

      {isError && (
        <div className="card flex flex-col items-center justify-center py-16 text-center">
          <AlertCircle className="w-12 h-12 text-v-red mb-4" />
          <p className="text-v-text font-medium">Failed to load notifications</p>
        </div>
      )}

      {!isLoading && !isError && notifications && notifications.length === 0 && (
        <div className="card flex flex-col items-center justify-center py-16 text-center">
          <Bell className="w-12 h-12 text-v-muted mb-4" />
          <p className="text-v-text font-medium text-lg">No notifications</p>
          <p className="text-v-muted text-sm mt-1">
            You'll see notifications here when something happens.
          </p>
        </div>
      )}

      {notifications && notifications.length > 0 && (
        <div className="space-y-2">
          {notifications.map((n: Notification) => (
            <div
              key={n.id}
              className={`card flex items-start gap-3 py-4 transition-all ${
                !n.read ? 'border-l-2 border-l-v-blue' : 'opacity-70'
              }`}
            >
              <div
                className={`w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0 ${
                  severityBg[n.severity] || severityBg.info
                }`}
              >
                {severityIcons[n.severity] || severityIcons.info}
              </div>
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2">
                  <p className="text-sm font-medium text-v-text">{n.title}</p>
                  {!n.read && (
                    <span className="w-2 h-2 rounded-full bg-v-blue flex-shrink-0" />
                  )}
                </div>
                {n.message && (
                  <p className="text-xs text-v-muted mt-0.5 line-clamp-2">{n.message}</p>
                )}
                <p className="text-xs text-v-muted/60 mt-1">{timeAgo(n.created_at)}</p>
              </div>
              <div className="flex items-center gap-1 flex-shrink-0">
                {!n.read && (
                  <button
                    onClick={() => markReadMut.mutate(n.id)}
                    className="p-1.5 rounded-lg text-v-muted hover:text-v-blue hover:bg-v-blue/10 transition-colors"
                    title="Mark as read"
                  >
                    <CheckCheck size={14} />
                  </button>
                )}
                <button
                  onClick={() => deleteMut.mutate(n.id)}
                  className="p-1.5 rounded-lg text-v-muted hover:text-v-red hover:bg-v-red/10 transition-colors"
                  title="Delete"
                >
                  <Trash2 size={14} />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
