import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { Lock, Monitor, Shield, Trash2 } from 'lucide-react'
import { useAuthStore } from '@/stores/authStore'
import { authApi } from '@/services/authApi'
import toast from 'react-hot-toast'

export default function ProfilePage() {
  const { user, refreshUser } = useAuthStore()
  const queryClient = useQueryClient()

  // Profile form state
  const [fullName, setFullName] = useState(user?.full_name || '')
  const [phone, setPhone] = useState(user?.phone || '')

  // Password form state
  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')

  // Active sessions
  const { data: sessions } = useQuery({
    queryKey: ['user-sessions'],
    queryFn: () => authApi.getSessions().then((r) => r.data),
  })

  // Update profile
  const updateProfile = useMutation({
    mutationFn: (data: { full_name?: string; phone?: string }) => authApi.updateMe(data),
    onSuccess: async () => {
      await refreshUser()
      toast.success('Profile updated')
    },
    onError: () => toast.error('Failed to update profile'),
  })

  // Change password
  const changePassword = useMutation({
    mutationFn: (data: { current_password: string; new_password: string }) =>
      authApi.changePassword(data),
    onSuccess: () => {
      toast.success('Password changed successfully')
      setCurrentPassword('')
      setNewPassword('')
      setConfirmPassword('')
    },
    onError: (err: any) => {
      const msg = err.response?.data?.detail || 'Failed to change password'
      toast.error(msg)
    },
  })

  // Revoke session
  const revokeSession = useMutation({
    mutationFn: (sessionId: string) => authApi.revokeSession(sessionId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['user-sessions'] })
      toast.success('Session revoked')
    },
    onError: () => toast.error('Failed to revoke session'),
  })

  const handleUpdateProfile = (e: React.FormEvent) => {
    e.preventDefault()
    updateProfile.mutate({ full_name: fullName, phone })
  }

  const handleChangePassword = (e: React.FormEvent) => {
    e.preventDefault()
    if (newPassword !== confirmPassword) {
      toast.error('Passwords do not match')
      return
    }
    if (newPassword.length < 8) {
      toast.error('Password must be at least 8 characters')
      return
    }
    changePassword.mutate({ current_password: currentPassword, new_password: newPassword })
  }

  const initials = user?.full_name
    ?.split(' ')
    .map((n) => n[0])
    .join('')
    .toUpperCase()
    .slice(0, 2) || 'U'

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-v-text">Profile</h1>
        <p className="text-sm text-v-muted mt-1">Manage your account information</p>
      </div>

      {/* Profile Info Card */}
      <div className="card">
        <div className="flex items-center gap-4 mb-6">
          <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-v-blue to-v-purple flex items-center justify-center">
            <span className="text-xl font-bold text-white">{initials}</span>
          </div>
          <div>
            <h2 className="text-lg font-semibold text-v-text">{user?.full_name}</h2>
            <p className="text-sm text-v-muted">{user?.email}</p>
            <div className="flex items-center gap-2 mt-1">
              {user?.email_verified && (
                <span className="inline-flex items-center gap-1 text-xs text-v-green bg-v-green/10 px-2 py-0.5 rounded-full">
                  <Shield size={10} /> Verified
                </span>
              )}
              {user?.roles?.map((role) => (
                <span key={role} className="text-xs text-v-purple bg-v-purple/10 px-2 py-0.5 rounded-full capitalize">
                  {role}
                </span>
              ))}
            </div>
          </div>
        </div>

        <form onSubmit={handleUpdateProfile} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-v-text mb-1.5">Full Name</label>
              <input
                type="text"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="input-field"
                placeholder="Your full name"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-v-text mb-1.5">Phone</label>
              <input
                type="tel"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                className="input-field"
                placeholder="+1 (555) 000-0000"
              />
            </div>
          </div>
          <div>
            <label className="block text-sm font-medium text-v-text mb-1.5">Email</label>
            <input
              type="email"
              value={user?.email || ''}
              disabled
              className="input-field opacity-50 cursor-not-allowed"
            />
          </div>
          <div className="flex justify-end">
            <button
              type="submit"
              disabled={updateProfile.isPending}
              className="btn-primary text-sm"
            >
              {updateProfile.isPending ? 'Saving...' : 'Save Changes'}
            </button>
          </div>
        </form>
      </div>

      {/* Change Password Card */}
      <div className="card">
        <div className="flex items-center gap-2 mb-4">
          <Lock size={18} className="text-v-muted" />
          <h2 className="text-lg font-semibold text-v-text">Change Password</h2>
        </div>
        <form onSubmit={handleChangePassword} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-v-text mb-1.5">Current Password</label>
            <input
              type="password"
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              className="input-field"
              required
            />
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-v-text mb-1.5">New Password</label>
              <input
                type="password"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                className="input-field"
                required
                minLength={8}
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-v-text mb-1.5">Confirm Password</label>
              <input
                type="password"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                className="input-field"
                required
                minLength={8}
              />
            </div>
          </div>
          <div className="flex justify-end">
            <button
              type="submit"
              disabled={changePassword.isPending}
              className="btn-primary text-sm"
            >
              {changePassword.isPending ? 'Changing...' : 'Change Password'}
            </button>
          </div>
        </form>
      </div>

      {/* Active Sessions Card */}
      <div className="card">
        <div className="flex items-center gap-2 mb-4">
          <Monitor size={18} className="text-v-muted" />
          <h2 className="text-lg font-semibold text-v-text">Active Sessions</h2>
        </div>
        {sessions && sessions.length > 0 ? (
          <div className="space-y-3">
            {sessions.map((session: any) => (
              <div key={session.id} className="flex items-center justify-between py-2 border-b border-v-grid/20 last:border-0">
                <div className="flex-1 min-w-0">
                  <p className="text-sm text-v-text truncate">
                    {session.user_agent?.split(' ').slice(0, 3).join(' ') || 'Unknown device'}
                  </p>
                  <p className="text-xs text-v-muted">
                    {session.ip_address || 'Unknown IP'} &middot; {session.login_time ? new Date(session.login_time).toLocaleString() : 'Unknown'}
                  </p>
                </div>
                <button
                  onClick={() => revokeSession.mutate(session.id)}
                  className="p-1.5 rounded-lg text-v-muted hover:text-v-red hover:bg-v-red/10 transition-colors flex-shrink-0"
                  title="Revoke session"
                >
                  <Trash2 size={14} />
                </button>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-sm text-v-muted">No active sessions found.</p>
        )}
      </div>
    </div>
  )
}
