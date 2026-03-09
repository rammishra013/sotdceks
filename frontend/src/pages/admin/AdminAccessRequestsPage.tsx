import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { Users, Check, X, Clock } from 'lucide-react'
import toast from 'react-hot-toast'
import api from '@/services/api'

interface AccessRequest {
  id: string
  user: {
    id: string
    email: string
    full_name: string
    phone: string | null
  }
  requested_role: string
  justification: string | null
  created_at: string
}

const adminApi = {
  getPendingAccessRequests: () =>
    api.get<AccessRequest[]>('/admin/access-requests/pending'),

  approveAccessRequest: (requestId: string) =>
    api.post(`/admin/access-requests/${requestId}/approve`),

  rejectAccessRequest: (requestId: string, reason: string) =>
    api.post(`/admin/access-requests/${requestId}/reject`, { reason }),
}

export default function AdminAccessRequestsPage() {
  const queryClient = useQueryClient()

  const { data: requests, isLoading } = useQuery({
    queryKey: ['access-requests-pending'],
    queryFn: () => adminApi.getPendingAccessRequests().then((r) => r.data),
  })

  const approveMutation = useMutation({
    mutationFn: (id: string) => adminApi.approveAccessRequest(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['access-requests-pending'] })
      toast.success('User approved successfully')
    },
    onError: (error: any) => {
      const msg = error.response?.data?.detail || 'Failed to approve user'
      toast.error(msg)
    },
  })

  const rejectMutation = useMutation({
    mutationFn: ({ id, reason }: { id: string; reason: string }) =>
      adminApi.rejectAccessRequest(id, reason),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['access-requests-pending'] })
      toast.success('Request rejected')
    },
    onError: (error: any) => {
      const msg = error.response?.data?.detail || 'Failed to reject request'
      toast.error(msg)
    },
  })

  const handleReject = (id: string) => {
    const reason = prompt('Please provide a reason for rejection:')
    if (reason && reason.trim()) {
      rejectMutation.mutate({ id, reason: reason.trim() })
    }
  }

  const getRoleBadgeColor = (role: string) => {
    switch (role) {
      case 'admin':
        return 'bg-v-red/10 text-v-red'
      case 'engineer':
        return 'bg-v-blue/10 text-v-blue'
      case 'viewer':
        return 'bg-v-green/10 text-v-green'
      default:
        return 'bg-v-muted/10 text-v-muted'
    }
  }

  if (isLoading) {
    return (
      <div className="max-w-5xl mx-auto">
        <div className="flex items-center gap-3 mb-6">
          <Users className="text-v-blue" size={28} />
          <h1 className="text-2xl font-bold text-v-text">Access Requests</h1>
        </div>
        <div className="card text-center py-12">
          <Clock size={48} className="mx-auto text-v-muted mb-4 animate-spin" />
          <p className="text-v-muted">Loading requests...</p>
        </div>
      </div>
    )
  }

  return (
    <div className="max-w-5xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center gap-3">
          <Users className="text-v-blue" size={28} />
          <div>
            <h1 className="text-2xl font-bold text-v-text">Access Requests</h1>
            <p className="text-sm text-v-muted">
              {requests?.length || 0} pending {requests?.length === 1 ? 'request' : 'requests'}
            </p>
          </div>
        </div>
      </div>

      {!requests || requests.length === 0 ? (
        <div className="card text-center py-16">
          <Check size={64} className="mx-auto text-v-green mb-4" />
          <h3 className="text-lg font-semibold text-v-text mb-2">All caught up!</h3>
          <p className="text-v-muted">No pending access requests at the moment</p>
        </div>
      ) : (
        <div className="space-y-4">
          {requests.map((req) => (
            <div key={req.id} className="card hover:border-v-grid transition-colors">
              <div className="flex items-start gap-4">
                {/* User Avatar */}
                <div className="w-12 h-12 rounded-xl bg-gradient-to-br from-v-blue to-v-purple flex items-center justify-center flex-shrink-0">
                  <span className="text-white font-bold text-lg">
                    {req.user.full_name
                      ?.split(' ')
                      .map((n) => n[0])
                      .join('')
                      .toUpperCase()
                      .slice(0, 2) || '??'}
                  </span>
                </div>

                {/* Request Details */}
                <div className="flex-1 min-w-0">
                  <div className="flex items-start justify-between gap-4 mb-2">
                    <div>
                      <h3 className="font-semibold text-v-text text-lg">{req.user.full_name}</h3>
                      <p className="text-sm text-v-muted">{req.user.email}</p>
                      {req.user.phone && (
                        <p className="text-sm text-v-muted">{req.user.phone}</p>
                      )}
                    </div>

                    {/* Role Badge */}
                    <span
                      className={`inline-block px-3 py-1 text-xs font-medium rounded-full capitalize ${getRoleBadgeColor(
                        req.requested_role
                      )}`}
                    >
                      {req.requested_role}
                    </span>
                  </div>

                  {/* Justification */}
                  {req.justification && (
                    <div className="mt-3 p-3 bg-v-bg-secondary rounded-lg border border-v-grid/30">
                      <p className="text-xs font-medium text-v-muted mb-1">JUSTIFICATION</p>
                      <p className="text-sm text-v-text">{req.justification}</p>
                    </div>
                  )}

                  {/* Timestamp */}
                  <p className="text-xs text-v-muted mt-3">
                    Requested {new Date(req.created_at).toLocaleString()}
                  </p>
                </div>
              </div>

              {/* Action Buttons */}
              <div className="flex gap-3 mt-4 pt-4 border-t border-v-grid/30">
                <button
                  onClick={() => approveMutation.mutate(req.id)}
                  disabled={approveMutation.isPending || rejectMutation.isPending}
                  className="flex-1 btn-primary text-sm py-2 flex items-center justify-center gap-2"
                >
                  <Check size={16} />
                  {approveMutation.isPending ? 'Approving...' : 'Approve'}
                </button>
                <button
                  onClick={() => handleReject(req.id)}
                  disabled={approveMutation.isPending || rejectMutation.isPending}
                  className="flex-1 btn-secondary text-sm py-2 flex items-center justify-center gap-2 text-v-red hover:bg-v-red/10"
                >
                  <X size={16} />
                  Reject
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
