/**
 * DeveloperPage — subscription management + area (machine) access management.
 * Only visible and accessible to users with the 'developer' role.
 */

import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import {
  ShieldCheck, ShieldOff, RefreshCw, Users, Cpu, ChevronDown, ChevronRight,
  CheckCircle2, XCircle, Calendar, Key, Copy, Check, Plus,
} from 'lucide-react'
import api from '@/services/api'

// ── Types ─────────────────────────────────────────────────────────────────

interface Machine {
  id: string
  name: string
  code: string | null
  area_path: string | null
}

interface UserAccess {
  user_id: string
  email: string
  full_name: string | null
  roles: string[]
  accessible_machine_ids: string[]
}

interface SubscriptionStatus {
  id: string
  start_date: string
  end_date: string
  days_remaining: number
  status: 'active' | 'expiring_soon' | 'expired'
}

interface ActivationCode {
  id: string
  code: string
  period_months: number
  is_used: boolean
  used_at: string | null
  created_at: string | null
}

// ── API calls ─────────────────────────────────────────────────────────────

const devApi = {
  getMachines: () => api.get<Machine[]>('/developer/machines').then(r => r.data),
  getUsers: () => api.get<UserAccess[]>('/developer/users').then(r => r.data),
  grantAccess: (userId: string, machineId: string) =>
    api.post(`/developer/users/${userId}/access/${machineId}`).then(r => r.data),
  revokeAccess: (userId: string, machineId: string) =>
    api.delete(`/developer/users/${userId}/access/${machineId}`).then(r => r.data),
  seedAccess: () => api.post('/developer/seed-access').then(r => r.data),
  getSubscription: () => api.get<SubscriptionStatus>('/developer/subscription').then(r => r.data),
  updateSubscription: (data: { start_date: string; end_date: string }) =>
    api.put<SubscriptionStatus>('/developer/subscription', data).then(r => r.data),
  getCodes: () => api.get<ActivationCode[]>('/developer/subscription/codes').then(r => r.data),
  generateCode: (period_months: number) =>
    api.post<ActivationCode>('/developer/subscription/codes', { period_months }).then(r => r.data),
}

// ── Helpers ───────────────────────────────────────────────────────────────

function addMonths(date: Date, months: number): Date {
  const d = new Date(date)
  d.setMonth(d.getMonth() + months)
  return d
}

function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString('en-US', { year: 'numeric', month: 'short', day: 'numeric' })
}

function statusBadge(status: string) {
  const map: Record<string, string> = {
    active: 'bg-v-green/10 text-v-green border-v-green/20',
    expiring_soon: 'bg-yellow-500/10 text-yellow-500 border-yellow-500/20',
    expired: 'bg-v-red/10 text-v-red border-v-red/20',
  }
  const labels: Record<string, string> = {
    active: 'Active',
    expiring_soon: 'Expiring Soon',
    expired: 'Expired',
  }
  return (
    <span className={`px-2.5 py-0.5 rounded-full text-xs font-medium border ${map[status] || map.active}`}>
      {labels[status] || status}
    </span>
  )
}

// ── Tab types ─────────────────────────────────────────────────────────────

type Tab = 'subscription' | 'access'

// ── Component ─────────────────────────────────────────────────────────────

export default function DeveloperPage() {
  const qc = useQueryClient()
  const [activeTab, setActiveTab] = useState<Tab>('subscription')
  const [expandedUser, setExpandedUser] = useState<string | null>(null)
  const [seedMessage, setSeedMessage] = useState<string | null>(null)
  const [copiedCode, setCopiedCode] = useState<string | null>(null)
  const [genPeriod, setGenPeriod] = useState<number>(3)

  // ── Access queries ──
  const { data: machines = [], isLoading: loadingMachines } = useQuery({
    queryKey: ['dev-machines'],
    queryFn: devApi.getMachines,
  })

  const { data: users = [], isLoading: loadingUsers } = useQuery({
    queryKey: ['dev-users'],
    queryFn: devApi.getUsers,
  })

  // ── Subscription queries ──
  const { data: subscription, isLoading: loadingSub } = useQuery({
    queryKey: ['dev-subscription'],
    queryFn: devApi.getSubscription,
  })

  const { data: codes = [], isLoading: loadingCodes } = useQuery({
    queryKey: ['dev-codes'],
    queryFn: devApi.getCodes,
  })

  // ── Access mutations ──
  const grantMutation = useMutation({
    mutationFn: ({ userId, machineId }: { userId: string; machineId: string }) =>
      devApi.grantAccess(userId, machineId),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['dev-users'] }),
  })

  const revokeMutation = useMutation({
    mutationFn: ({ userId, machineId }: { userId: string; machineId: string }) =>
      devApi.revokeAccess(userId, machineId),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['dev-users'] }),
  })

  const seedMutation = useMutation({
    mutationFn: devApi.seedAccess,
    onSuccess: (data: { message: string }) => {
      setSeedMessage(data.message)
      qc.invalidateQueries({ queryKey: ['dev-users'] })
      setTimeout(() => setSeedMessage(null), 5000)
    },
  })

  // ── Subscription mutations ──
  const updateSubMutation = useMutation({
    mutationFn: devApi.updateSubscription,
    onSuccess: () => qc.invalidateQueries({ queryKey: ['dev-subscription'] }),
  })

  const generateCodeMutation = useMutation({
    mutationFn: devApi.generateCode,
    onSuccess: () => qc.invalidateQueries({ queryKey: ['dev-codes'] }),
  })

  const toggleAccess = (userId: string, machineId: string, hasAccess: boolean) => {
    if (hasAccess) {
      revokeMutation.mutate({ userId, machineId })
    } else {
      grantMutation.mutate({ userId, machineId })
    }
  }

  const applyPreset = (months: number) => {
    const now = new Date()
    const end = addMonths(now, months)
    updateSubMutation.mutate({
      start_date: now.toISOString(),
      end_date: end.toISOString(),
    })
  }

  const copyCode = (code: string) => {
    navigator.clipboard.writeText(code)
    setCopiedCode(code)
    setTimeout(() => setCopiedCode(null), 2000)
  }

  const busy = grantMutation.isPending || revokeMutation.isPending

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-v-text">Developer Console</h1>
        <p className="text-sm text-v-muted mt-1">
          Manage subscription, activation codes, and equipment area access.
        </p>
      </div>

      {/* Tab bar */}
      <div className="flex gap-1 border-b border-v-grid/20">
        <button
          onClick={() => setActiveTab('subscription')}
          className={`px-4 py-2.5 text-sm font-medium border-b-2 transition-colors ${
            activeTab === 'subscription'
              ? 'border-v-blue text-v-blue'
              : 'border-transparent text-v-muted hover:text-v-text'
          }`}
        >
          <span className="flex items-center gap-2"><Calendar size={14} /> Subscription</span>
        </button>
        <button
          onClick={() => setActiveTab('access')}
          className={`px-4 py-2.5 text-sm font-medium border-b-2 transition-colors ${
            activeTab === 'access'
              ? 'border-v-blue text-v-blue'
              : 'border-transparent text-v-muted hover:text-v-text'
          }`}
        >
          <span className="flex items-center gap-2"><Users size={14} /> Area Access</span>
        </button>
      </div>

      {/* ── Subscription Tab ── */}
      {activeTab === 'subscription' && (
        <div className="space-y-6">
          {/* Status card */}
          <div className="card">
            <div className="flex items-center gap-2 mb-4">
              <Calendar size={16} className="text-v-blue" />
              <h2 className="font-semibold text-v-text">Current Subscription</h2>
            </div>
            {loadingSub ? (
              <p className="text-sm text-v-muted">Loading...</p>
            ) : subscription ? (
              <div className="space-y-4">
                <div className="flex items-center gap-3 flex-wrap">
                  {statusBadge(subscription.status)}
                  <span className="text-sm text-v-muted">
                    {subscription.days_remaining} days remaining
                  </span>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div className="p-3 rounded-lg bg-v-grid/10 border border-v-grid/20">
                    <p className="text-[11px] text-v-muted uppercase tracking-wider mb-1">Start Date</p>
                    <p className="text-sm font-medium text-v-text">{formatDate(subscription.start_date)}</p>
                  </div>
                  <div className="p-3 rounded-lg bg-v-grid/10 border border-v-grid/20">
                    <p className="text-[11px] text-v-muted uppercase tracking-wider mb-1">End Date</p>
                    <p className="text-sm font-medium text-v-text">{formatDate(subscription.end_date)}</p>
                  </div>
                </div>
              </div>
            ) : (
              <p className="text-sm text-v-muted">No subscription found.</p>
            )}
          </div>

          {/* Quick presets */}
          <div className="card">
            <h3 className="font-semibold text-v-text mb-3">Set Subscription</h3>
            <p className="text-xs text-v-muted mb-4">
              Quick presets start from today. Use custom dates for precise control.
            </p>
            <div className="flex flex-wrap gap-2 mb-4">
              {[
                { label: '+3 Months', months: 3 },
                { label: '+6 Months', months: 6 },
                { label: '+1 Year', months: 12 },
              ].map(p => (
                <button
                  key={p.months}
                  onClick={() => applyPreset(p.months)}
                  disabled={updateSubMutation.isPending}
                  className="px-4 py-2 rounded-lg bg-v-blue/10 text-v-blue hover:bg-v-blue/20 transition-colors text-sm font-medium border border-v-blue/20 disabled:opacity-50"
                >
                  {p.label}
                </button>
              ))}
            </div>
            {updateSubMutation.isSuccess && (
              <p className="text-sm text-v-green">Subscription updated.</p>
            )}
          </div>

          {/* Activation codes */}
          <div className="card">
            <div className="flex items-center gap-2 mb-4">
              <Key size={16} className="text-v-purple" />
              <h2 className="font-semibold text-v-text">Activation Codes</h2>
            </div>

            <div className="flex items-center gap-3 mb-4 flex-wrap">
              <select
                value={genPeriod}
                onChange={e => setGenPeriod(Number(e.target.value))}
                className="input-field w-auto text-sm"
              >
                <option value={3}>3 Months</option>
                <option value={6}>6 Months</option>
                <option value={12}>1 Year</option>
              </select>
              <button
                onClick={() => generateCodeMutation.mutate(genPeriod)}
                disabled={generateCodeMutation.isPending}
                className="flex items-center gap-2 px-4 py-2 rounded-lg bg-v-purple/10 text-v-purple hover:bg-v-purple/20 transition-colors text-sm font-medium border border-v-purple/20 disabled:opacity-50"
              >
                <Plus size={14} />
                Generate Code
              </button>
            </div>

            {loadingCodes ? (
              <p className="text-sm text-v-muted">Loading...</p>
            ) : codes.length === 0 ? (
              <p className="text-sm text-v-muted">No activation codes generated yet.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="text-left text-v-muted border-b border-v-grid/20">
                      <th className="pb-2 pr-4 font-medium">Code</th>
                      <th className="pb-2 pr-4 font-medium">Period</th>
                      <th className="pb-2 pr-4 font-medium">Status</th>
                      <th className="pb-2 pr-4 font-medium">Created</th>
                      <th className="pb-2 font-medium"></th>
                    </tr>
                  </thead>
                  <tbody>
                    {codes.map(c => (
                      <tr key={c.id} className="border-b border-v-grid/10">
                        <td className="py-2.5 pr-4 font-mono text-v-text">{c.code}</td>
                        <td className="py-2.5 pr-4 text-v-muted">
                          {c.period_months === 12 ? '1 Year' : `${c.period_months} Months`}
                        </td>
                        <td className="py-2.5 pr-4">
                          {c.is_used ? (
                            <span className="text-v-muted text-xs">Used {c.used_at ? formatDate(c.used_at) : ''}</span>
                          ) : (
                            <span className="text-v-green text-xs font-medium">Available</span>
                          )}
                        </td>
                        <td className="py-2.5 pr-4 text-v-muted">
                          {c.created_at ? formatDate(c.created_at) : '-'}
                        </td>
                        <td className="py-2.5">
                          {!c.is_used && (
                            <button
                              onClick={() => copyCode(c.code)}
                              className="flex items-center gap-1 text-v-blue hover:text-v-blue/80 text-xs"
                            >
                              {copiedCode === c.code ? <><Check size={12} /> Copied</> : <><Copy size={12} /> Copy</>}
                            </button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {/* ── Area Access Tab ── */}
      {activeTab === 'access' && (
        <div className="space-y-6">
          {/* Seed button */}
          <div className="flex justify-end">
            <button
              onClick={() => seedMutation.mutate()}
              disabled={seedMutation.isPending}
              className="flex items-center gap-2 px-4 py-2 rounded-lg bg-v-blue/10 text-v-blue hover:bg-v-blue/20 transition-colors text-sm font-medium border border-v-blue/20 disabled:opacity-50"
            >
              <RefreshCw size={14} className={seedMutation.isPending ? 'animate-spin' : ''} />
              Seed All Access (Train 1)
            </button>
          </div>

          {seedMessage && (
            <div className="p-3 rounded-lg bg-v-green/10 border border-v-green/20 text-sm text-v-green">
              {seedMessage}
            </div>
          )}

          {/* Machines overview */}
          <div className="card">
            <div className="flex items-center gap-2 mb-4">
              <Cpu size={16} className="text-v-blue" />
              <h2 className="font-semibold text-v-text">Available Equipment</h2>
              <span className="ml-auto text-xs text-v-muted">{machines.length} machine{machines.length !== 1 ? 's' : ''}</span>
            </div>
            {loadingMachines ? (
              <p className="text-sm text-v-muted">Loading...</p>
            ) : machines.length === 0 ? (
              <p className="text-sm text-v-muted">No machines found. Upload data first to auto-discover equipment.</p>
            ) : (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                {machines.map(m => (
                  <div key={m.id} className="flex items-center gap-3 p-3 rounded-lg bg-v-grid/10 border border-v-grid/20">
                    <Cpu size={14} className="text-v-green flex-shrink-0" />
                    <div className="min-w-0">
                      <p className="text-sm font-medium text-v-text truncate">{m.name}</p>
                      {m.area_path && m.area_path !== m.name && (
                        <p className="text-[11px] text-v-muted truncate">{m.area_path}</p>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* User access matrix */}
          <div className="card">
            <div className="flex items-center gap-2 mb-4">
              <Users size={16} className="text-v-purple" />
              <h2 className="font-semibold text-v-text">User Area Access</h2>
              <span className="ml-auto text-xs text-v-muted">{users.length} user{users.length !== 1 ? 's' : ''}</span>
            </div>

            {loadingUsers ? (
              <p className="text-sm text-v-muted">Loading...</p>
            ) : users.length === 0 ? (
              <p className="text-sm text-v-muted">No users found.</p>
            ) : (
              <div className="space-y-2">
                {users.map(u => {
                  const isExpanded = expandedUser === u.user_id
                  return (
                    <div key={u.user_id} className="border border-v-grid/20 rounded-lg overflow-hidden">
                      {/* User header row */}
                      <button
                        onClick={() => setExpandedUser(isExpanded ? null : u.user_id)}
                        className="w-full flex items-center gap-3 px-4 py-3 hover:bg-v-grid/10 transition-colors text-left"
                      >
                        <div className="w-7 h-7 rounded-full bg-gradient-to-br from-v-blue to-v-purple flex items-center justify-center flex-shrink-0">
                          <span className="text-xs font-semibold text-white">
                            {(u.full_name || u.email).slice(0, 2).toUpperCase()}
                          </span>
                        </div>
                        <div className="flex-1 min-w-0">
                          <p className="text-sm font-medium text-v-text truncate">{u.full_name || u.email}</p>
                          <p className="text-[11px] text-v-muted truncate">{u.email} · {u.roles.join(', ')}</p>
                        </div>
                        <div className="flex items-center gap-2 flex-shrink-0">
                          <span className="text-xs text-v-muted">
                            {u.accessible_machine_ids.length} / {machines.length} machines
                          </span>
                          {isExpanded ? <ChevronDown size={14} className="text-v-muted" /> : <ChevronRight size={14} className="text-v-muted" />}
                        </div>
                      </button>

                      {/* Expanded access toggles */}
                      {isExpanded && (
                        <div className="border-t border-v-grid/20 px-4 py-3 bg-v-grid/5 space-y-2">
                          {machines.length === 0 && (
                            <p className="text-xs text-v-muted">No machines available yet.</p>
                          )}
                          {machines.map(m => {
                            const hasAccess = u.accessible_machine_ids.includes(m.id)
                            return (
                              <div key={m.id} className="flex items-center justify-between">
                                <div className="flex items-center gap-2">
                                  {hasAccess
                                    ? <CheckCircle2 size={14} className="text-v-green" />
                                    : <XCircle size={14} className="text-v-muted/40" />
                                  }
                                  <span className="text-sm text-v-text">{m.area_path || m.name}</span>
                                </div>
                                <button
                                  onClick={() => toggleAccess(u.user_id, m.id, hasAccess)}
                                  disabled={busy}
                                  className={`flex items-center gap-1.5 px-3 py-1 rounded-md text-xs font-medium transition-colors disabled:opacity-50 ${
                                    hasAccess
                                      ? 'bg-v-red/10 text-v-red hover:bg-v-red/20 border border-v-red/20'
                                      : 'bg-v-green/10 text-v-green hover:bg-v-green/20 border border-v-green/20'
                                  }`}
                                >
                                  {hasAccess
                                    ? <><ShieldOff size={11} /> Revoke</>
                                    : <><ShieldCheck size={11} /> Grant</>
                                  }
                                </button>
                              </div>
                            )
                          })}
                        </div>
                      )}
                    </div>
                  )
                })}
              </div>
            )}
          </div>

          {/* Info box */}
          <div className="p-4 rounded-xl border border-v-blue/20 bg-v-blue/5 text-sm text-v-muted space-y-1">
            <p className="font-medium text-v-text">How area access works</p>
            <p>Users can only upload data and run analysis for machines they have been granted access to.</p>
            <p>Use <strong className="text-v-text">Seed All Access (Train 1)</strong> to give all current users access to all existing equipment at once — useful after initial data load.</p>
            <p>As new equipment areas (Train 2, etc.) are added, grant access individually per user.</p>
          </div>
        </div>
      )}
    </div>
  )
}
