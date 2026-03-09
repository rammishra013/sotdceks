import { useEffect, useState } from 'react'
import { Moon, SunMedium, Monitor, Bell, Clock, Shield, Loader2, Check } from 'lucide-react'
import { useUiStore } from '@/stores/uiStore'
import { useAuthStore } from '@/stores/authStore'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { preferencesApi, type UserPreferences } from '@/services/preferencesApi'

export default function SettingsPage() {
  const { theme, setTheme, unitHz, setUnitHz } = useUiStore()
  const { user } = useAuthStore()
  const queryClient = useQueryClient()
  const [saved, setSaved] = useState(false)

  const { data: prefs, isLoading } = useQuery({
    queryKey: ['preferences'],
    queryFn: () => preferencesApi.get().then((r) => r.data),
  })

  // Local state for form fields — synced from server on load
  const [notifications, setNotifications] = useState({
    analysis_complete: true,
    report_generated: true,
    data_upload: true,
    security_alerts: true,
  })
  const [sessionTimeout, setSessionTimeout] = useState(30)

  useEffect(() => {
    if (prefs) {
      setNotifications(prefs.notifications)
      setSessionTimeout(prefs.session_timeout_minutes)
      // Sync theme & unit from server if different
      if (prefs.theme !== theme) setTheme(prefs.theme as 'light' | 'dark')
      if (prefs.unit_hz !== unitHz) setUnitHz(prefs.unit_hz)
    }
  }, [prefs])

  const saveMutation = useMutation({
    mutationFn: (data: UserPreferences) => preferencesApi.update(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['preferences'] })
      setSaved(true)
      setTimeout(() => setSaved(false), 2000)
    },
  })

  const saveAll = (overrides?: Partial<UserPreferences>) => {
    const payload: UserPreferences = {
      theme,
      unit_hz: unitHz,
      session_timeout_minutes: sessionTimeout,
      notifications,
      ...overrides,
    }
    saveMutation.mutate(payload)
  }

  const handleThemeChange = (value: 'light' | 'dark') => {
    setTheme(value)
    saveAll({ theme: value })
  }

  const handleUnitChange = (hz: boolean) => {
    setUnitHz(hz)
    saveAll({ unit_hz: hz })
  }

  const handleNotificationToggle = (key: keyof typeof notifications) => {
    const updated = { ...notifications, [key]: !notifications[key] }
    setNotifications(updated)
    saveAll({ notifications: updated })
  }

  const handleTimeoutChange = (value: number) => {
    setSessionTimeout(value)
    saveAll({ session_timeout_minutes: value })
  }

  const themeOptions = [
    { value: 'light' as const, label: 'Light', icon: <SunMedium size={18} /> },
    { value: 'dark' as const, label: 'Dark', icon: <Moon size={18} /> },
  ]

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <Loader2 className="w-6 h-6 animate-spin text-v-muted" />
      </div>
    )
  }

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-v-text">Settings</h1>
          <p className="text-sm text-v-muted mt-1">Configure your application preferences</p>
        </div>
        {saved && (
          <div className="flex items-center gap-1.5 text-v-green text-sm font-medium animate-fade-in">
            <Check size={16} />
            Saved
          </div>
        )}
      </div>

      {/* Appearance */}
      <div className="card">
        <div className="flex items-center gap-2 mb-4">
          <Monitor size={18} className="text-v-muted" />
          <h2 className="text-lg font-semibold text-v-text">Appearance</h2>
        </div>
        <div className="space-y-5">
          <div>
            <label className="block text-sm font-medium text-v-text mb-3">Theme</label>
            <div className="flex gap-3">
              {themeOptions.map((opt) => (
                <button
                  key={opt.value}
                  onClick={() => handleThemeChange(opt.value)}
                  className={`flex items-center gap-2 px-4 py-2.5 rounded-lg border text-sm font-medium transition-all ${
                    theme === opt.value
                      ? 'border-v-blue bg-v-blue/10 text-v-blue'
                      : 'border-v-grid/50 text-v-muted hover:border-v-grid hover:text-v-text'
                  }`}
                >
                  {opt.icon}
                  {opt.label}
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-v-text mb-3">Frequency Unit</label>
            <div className="flex gap-3">
              {[
                { value: true, label: 'Hz' },
                { value: false, label: 'CPM' },
              ].map((opt) => (
                <button
                  key={String(opt.value)}
                  onClick={() => handleUnitChange(opt.value)}
                  className={`px-4 py-2.5 rounded-lg border text-sm font-medium transition-all ${
                    unitHz === opt.value
                      ? 'border-v-blue bg-v-blue/10 text-v-blue'
                      : 'border-v-grid/50 text-v-muted hover:border-v-grid hover:text-v-text'
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Notifications */}
      <div className="card">
        <div className="flex items-center gap-2 mb-4">
          <Bell size={18} className="text-v-muted" />
          <h2 className="text-lg font-semibold text-v-text">Notifications</h2>
        </div>
        <div className="space-y-4">
          <ToggleSetting
            label="Analysis complete"
            description="Get notified when an analysis run finishes"
            checked={notifications.analysis_complete}
            onChange={() => handleNotificationToggle('analysis_complete')}
          />
          <ToggleSetting
            label="Report generated"
            description="Get notified when a PDF/DOCX report is ready"
            checked={notifications.report_generated}
            onChange={() => handleNotificationToggle('report_generated')}
          />
          <ToggleSetting
            label="Data upload status"
            description="Get notified on successful or failed uploads"
            checked={notifications.data_upload}
            onChange={() => handleNotificationToggle('data_upload')}
          />
          <ToggleSetting
            label="Security alerts"
            description="Notifications about login attempts and account changes"
            checked={notifications.security_alerts}
            onChange={() => handleNotificationToggle('security_alerts')}
          />
        </div>
      </div>

      {/* Session & Security */}
      <div className="card">
        <div className="flex items-center gap-2 mb-4">
          <Shield size={18} className="text-v-muted" />
          <h2 className="text-lg font-semibold text-v-text">Security</h2>
        </div>
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-v-text">Session timeout</p>
              <p className="text-xs text-v-muted">Auto-logout after inactivity</p>
            </div>
            <select
              className="input-field w-auto text-sm"
              value={sessionTimeout}
              onChange={(e) => handleTimeoutChange(Number(e.target.value))}
            >
              <option value={15}>15 minutes</option>
              <option value={30}>30 minutes</option>
              <option value={60}>1 hour</option>
              <option value={120}>2 hours</option>
            </select>
          </div>
        </div>
      </div>

      {/* Account Info */}
      <div className="card">
        <div className="flex items-center gap-2 mb-4">
          <Clock size={18} className="text-v-muted" />
          <h2 className="text-lg font-semibold text-v-text">Account</h2>
        </div>
        <div className="space-y-2 text-sm">
          <div className="flex justify-between py-1">
            <span className="text-v-muted">Email</span>
            <span className="text-v-text font-medium">{user?.email}</span>
          </div>
          <div className="flex justify-between py-1">
            <span className="text-v-muted">Role</span>
            <span className="text-v-text font-medium capitalize">{user?.roles?.join(', ') || 'viewer'}</span>
          </div>
          <div className="flex justify-between py-1">
            <span className="text-v-muted">Status</span>
            <span className={`font-medium ${user?.is_active ? 'text-v-green' : 'text-v-red'}`}>
              {user?.is_active ? 'Active' : 'Inactive'}
            </span>
          </div>
        </div>
      </div>
    </div>
  )
}

function ToggleSetting({ label, description, checked, onChange }: {
  label: string
  description: string
  checked: boolean
  onChange: () => void
}) {
  return (
    <label className="flex items-center justify-between cursor-pointer">
      <div>
        <p className="text-sm font-medium text-v-text">{label}</p>
        <p className="text-xs text-v-muted">{description}</p>
      </div>
      <div className="relative" onClick={onChange}>
        <input type="checkbox" checked={checked} readOnly className="sr-only peer" />
        <div className="w-10 h-5 bg-v-grid/60 rounded-full peer-checked:bg-v-blue transition-colors" />
        <div className="absolute left-0.5 top-0.5 w-4 h-4 bg-white rounded-full shadow peer-checked:translate-x-5 transition-transform" />
      </div>
    </label>
  )
}
