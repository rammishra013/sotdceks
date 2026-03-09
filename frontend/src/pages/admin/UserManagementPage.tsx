import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import {
  Users,
  Loader2,
  AlertCircle,
  Search,
  ShieldCheck,
  ShieldOff,
  UserPlus,
  Download,
  Trash2,
} from 'lucide-react'
import toast from 'react-hot-toast'
import { adminApi, type AdminUser } from '../../services/adminApi'
import { exportToCsv } from '../../utils/exportCsv'

export default function UserManagementPage() {
  const queryClient = useQueryClient()
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(0)
  const pageSize = 20

  // Create user form state
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null)
  const [showCreateForm, setShowCreateForm] = useState(false)
  const [newEmail, setNewEmail] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [newFullName, setNewFullName] = useState('')
  const [newPhone, setNewPhone] = useState('')
  const [newRole, setNewRole] = useState('viewer')

  const { data, isLoading, isError } = useQuery({
    queryKey: ['admin-users', search, page],
    queryFn: () =>
      adminApi
        .listUsers({
          limit: pageSize,
          offset: page * pageSize,
          search: search || undefined,
        })
        .then((r) => r.data),
  })

  const activateMut = useMutation({
    mutationFn: (userId: string) => adminApi.activateUser(userId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['admin-users'] })
      toast.success('User activated')
    },
    onError: () => toast.error('Failed to activate user'),
  })

  const deactivateMut = useMutation({
    mutationFn: (userId: string) => adminApi.deactivateUser(userId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['admin-users'] })
      toast.success('User deactivated')
    },
    onError: () => toast.error('Failed to deactivate user'),
  })

  const assignRoleMut = useMutation({
    mutationFn: ({ userId, role }: { userId: string; role: string }) =>
      adminApi.assignRole(userId, role),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['admin-users'] })
      toast.success('Role assigned')
    },
    onError: () => toast.error('Failed to assign role'),
  })

  const removeRoleMut = useMutation({
    mutationFn: ({ userId, role }: { userId: string; role: string }) =>
      adminApi.removeRole(userId, role),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['admin-users'] })
      toast.success('Role removed')
    },
    onError: () => toast.error('Failed to remove role'),
  })

  const createUserMut = useMutation({
    mutationFn: (data: { email: string; password: string; full_name: string; phone?: string; role: string }) =>
      adminApi.createUser(data),
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ['admin-users'] })
      toast.success(res.data.message)
      setShowCreateForm(false)
      setNewEmail('')
      setNewPassword('')
      setNewFullName('')
      setNewPhone('')
      setNewRole('viewer')
    },
    onError: (err: any) => {
      const msg = err.response?.data?.detail || 'Failed to create user'
      toast.error(msg)
    },
  })

  const deleteUserMut = useMutation({
    mutationFn: (userId: string) => adminApi.deleteUser(userId),
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ['admin-users'] })
      toast.success(res.data.message)
      setConfirmDeleteId(null)
    },
    onError: (err: any) => {
      const msg = err.response?.data?.detail || 'Failed to delete user'
      toast.error(msg)
      setConfirmDeleteId(null)
    },
  })

  const handleCreateUser = (e: React.FormEvent) => {
    e.preventDefault()
    createUserMut.mutate({
      email: newEmail,
      password: newPassword,
      full_name: newFullName,
      phone: newPhone || undefined,
      role: newRole,
    })
  }

  const { data: roles } = useQuery({
    queryKey: ['admin-roles'],
    queryFn: () => adminApi.listRoles().then((r) => r.data),
  })

  const users = data?.users || []
  const total = data?.total || 0
  const totalPages = Math.ceil(total / pageSize)

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-v-text flex items-center gap-2">
          <Users className="w-6 h-6 text-v-blue" />
          User Management
        </h1>
        <p className="text-sm text-v-muted mt-1">
          Manage users, roles, and access control
        </p>
      </div>

      <div className="flex items-center gap-3">
        <button
          onClick={() => setShowCreateForm(!showCreateForm)}
          className="btn-primary text-sm flex items-center gap-2"
        >
          <UserPlus size={14} />
          Create User
        </button>
        {users.length > 0 && (
          <button
            onClick={() =>
              exportToCsv(
                'users.csv',
                users.map((u: AdminUser) => ({
                  name: u.full_name || '',
                  email: u.email,
                  status: u.is_active ? 'Active' : 'Inactive',
                  email_verified: u.email_verified ? 'Yes' : 'No',
                  roles: u.roles.join('; '),
                  joined: u.created_at || '',
                }))
              )
            }
            className="btn-secondary text-sm flex items-center gap-2"
          >
            <Download size={14} />
            Export CSV
          </button>
        )}
      </div>

      {/* Create User Form */}
      {showCreateForm && (
        <div className="card">
          <h3 className="text-sm font-semibold text-v-text mb-4">Create New User</h3>
          <form onSubmit={handleCreateUser} className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-medium text-v-muted mb-1">Full Name *</label>
                <input
                  type="text"
                  value={newFullName}
                  onChange={(e) => setNewFullName(e.target.value)}
                  className="input-field"
                  placeholder="User Name"
                  required
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-v-muted mb-1">Email *</label>
                <input
                  type="email"
                  value={newEmail}
                  onChange={(e) => setNewEmail(e.target.value)}
                  className="input-field"
                  placeholder="user@company.com"
                  required
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-v-muted mb-1">Password *</label>
                <input
                  type="password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  className="input-field"
                  placeholder="Min 8 chars, upper+lower+digit+special"
                  required
                  minLength={8}
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-v-muted mb-1">Phone</label>
                <input
                  type="tel"
                  value={newPhone}
                  onChange={(e) => setNewPhone(e.target.value)}
                  className="input-field"
                  placeholder="+1 (555) 000-0000"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-v-muted mb-1">Role *</label>
                <select
                  value={newRole}
                  onChange={(e) => setNewRole(e.target.value)}
                  className="input-field"
                >
                  <option value="viewer">Viewer</option>
                  <option value="engineer">Engineer</option>
                  <option value="admin">Admin</option>
                </select>
              </div>
            </div>
            <div className="flex items-center gap-3 pt-2">
              <button
                type="submit"
                disabled={createUserMut.isPending}
                className="btn-primary text-sm"
              >
                {createUserMut.isPending ? 'Creating...' : 'Create User'}
              </button>
              <button
                type="button"
                onClick={() => setShowCreateForm(false)}
                className="btn-secondary text-sm"
              >
                Cancel
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Search */}
      <div className="card">
        <div className="relative">
          <Search
            size={16}
            className="absolute left-3 top-1/2 -translate-y-1/2 text-v-muted"
          />
          <input
            type="text"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value)
              setPage(0)
            }}
            placeholder="Search by name or email..."
            className="input-field pl-9"
          />
        </div>
      </div>

      {isLoading && (
        <div className="card flex items-center justify-center py-16">
          <Loader2 className="w-8 h-8 text-v-blue animate-spin" />
        </div>
      )}

      {isError && (
        <div className="card flex flex-col items-center justify-center py-16 text-center">
          <AlertCircle className="w-12 h-12 text-v-red mb-4" />
          <p className="text-v-text font-medium">Failed to load users</p>
          <p className="text-v-muted text-sm mt-1">
            Admin access required.
          </p>
        </div>
      )}

      {!isLoading && !isError && users.length === 0 && (
        <div className="card flex flex-col items-center justify-center py-16 text-center">
          <Users className="w-12 h-12 text-v-muted mb-4" />
          <p className="text-v-text font-medium">No users found</p>
        </div>
      )}

      {users.length > 0 && (
        <>
          <div className="card overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-v-grid/30">
                    <th className="px-3 py-2 text-xs font-semibold uppercase text-v-muted">
                      User
                    </th>
                    <th className="px-3 py-2 text-xs font-semibold uppercase text-v-muted">
                      Status
                    </th>
                    <th className="px-3 py-2 text-xs font-semibold uppercase text-v-muted">
                      Roles
                    </th>
                    <th className="px-3 py-2 text-xs font-semibold uppercase text-v-muted">
                      Joined
                    </th>
                    <th className="px-3 py-2 text-xs font-semibold uppercase text-v-muted">
                      Actions
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-v-grid/20">
                  {users.map((u: AdminUser) => (
                    <tr key={u.id} className="hover:bg-v-grid/10">
                      <td className="px-3 py-3">
                        <div>
                          <p className="text-sm font-medium text-v-text">
                            {u.full_name || 'No name'}
                          </p>
                          <p className="text-xs text-v-muted">{u.email}</p>
                        </div>
                      </td>
                      <td className="px-3 py-3">
                        <span
                          className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium ${
                            u.is_active
                              ? 'bg-v-green/20 text-v-green'
                              : 'bg-v-red/20 text-v-red'
                          }`}
                        >
                          {u.is_active ? 'Active' : 'Inactive'}
                        </span>
                        {!u.email_verified && (
                          <span className="ml-1 inline-flex px-2 py-0.5 rounded-full text-xs bg-v-yellow/20 text-v-yellow">
                            Unverified
                          </span>
                        )}
                      </td>
                      <td className="px-3 py-3">
                        <div className="flex flex-wrap gap-1">
                          {u.roles.map((r) => (
                            <span
                              key={r}
                              className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs bg-v-purple/20 text-v-purple"
                            >
                              {r}
                              <button
                                onClick={() =>
                                  removeRoleMut.mutate({ userId: u.id, role: r })
                                }
                                className="ml-0.5 hover:text-v-red"
                                title={`Remove ${r} role`}
                              >
                                &times;
                              </button>
                            </span>
                          ))}
                          {/* Add role dropdown */}
                          {roles && roles.length > 0 && (
                            <select
                              className="text-xs bg-transparent border border-v-grid/40 rounded px-1 py-0.5 text-v-muted"
                              defaultValue=""
                              onChange={(e) => {
                                if (e.target.value) {
                                  assignRoleMut.mutate({
                                    userId: u.id,
                                    role: e.target.value,
                                  })
                                  e.target.value = ''
                                }
                              }}
                            >
                              <option value="">+ Role</option>
                              {roles
                                .filter(
                                  (r: { name: string }) =>
                                    !u.roles.includes(r.name)
                                )
                                .map((r: { id: string; name: string }) => (
                                  <option key={r.id} value={r.name}>
                                    {r.name}
                                  </option>
                                ))}
                            </select>
                          )}
                        </div>
                      </td>
                      <td className="px-3 py-3 text-xs text-v-muted whitespace-nowrap">
                        {u.created_at
                          ? new Date(u.created_at).toLocaleDateString()
                          : '-'}
                      </td>
                      <td className="px-3 py-3">
                        <div className="flex items-center gap-1">
                          {u.is_active ? (
                            <button
                              onClick={() => deactivateMut.mutate(u.id)}
                              className="flex items-center gap-1 text-xs text-v-red hover:bg-v-red/10 px-2 py-1 rounded transition-colors"
                              title="Deactivate user"
                            >
                              <ShieldOff size={12} />
                              Deactivate
                            </button>
                          ) : (
                            <button
                              onClick={() => activateMut.mutate(u.id)}
                              className="flex items-center gap-1 text-xs text-v-green hover:bg-v-green/10 px-2 py-1 rounded transition-colors"
                              title="Activate user"
                            >
                              <ShieldCheck size={12} />
                              Activate
                            </button>
                          )}
                          {confirmDeleteId === u.id ? (
                            <span className="flex items-center gap-1 ml-1">
                              <span className="text-xs text-v-muted">Sure?</span>
                              <button
                                onClick={() => deleteUserMut.mutate(u.id)}
                                disabled={deleteUserMut.isPending}
                                className="text-xs text-white bg-v-red px-2 py-0.5 rounded hover:opacity-90 transition-opacity disabled:opacity-50"
                              >
                                Yes
                              </button>
                              <button
                                onClick={() => setConfirmDeleteId(null)}
                                className="text-xs text-v-muted hover:text-v-text px-2 py-0.5 rounded border border-v-grid/40 transition-colors"
                              >
                                No
                              </button>
                            </span>
                          ) : (
                            <button
                              onClick={() => setConfirmDeleteId(u.id)}
                              className="flex items-center gap-1 text-xs text-v-muted hover:text-v-red hover:bg-v-red/10 px-2 py-1 rounded transition-colors ml-1"
                              title="Delete user permanently"
                            >
                              <Trash2 size={12} />
                              Delete
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Pagination */}
          {totalPages > 1 && (
            <div className="flex items-center justify-between">
              <p className="text-xs text-v-muted">
                Showing {page * pageSize + 1}–
                {Math.min((page + 1) * pageSize, total)} of {total}
              </p>
              <div className="flex gap-2">
                <button
                  onClick={() => setPage(Math.max(0, page - 1))}
                  disabled={page === 0}
                  className="btn-secondary text-sm px-3 py-1 disabled:opacity-40"
                >
                  Prev
                </button>
                <button
                  onClick={() => setPage(Math.min(totalPages - 1, page + 1))}
                  disabled={page >= totalPages - 1}
                  className="btn-secondary text-sm px-3 py-1 disabled:opacity-40"
                >
                  Next
                </button>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  )
}
