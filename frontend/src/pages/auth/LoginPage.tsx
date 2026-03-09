import { useState, useEffect } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { Eye, EyeOff, AlertCircle, CheckCircle2, Send, KeyRound } from 'lucide-react'
import axios from 'axios'
import { authApi } from '@/services/authApi'
import { useAuthStore } from '@/stores/authStore'
import toast from 'react-hot-toast'

const API_URL = import.meta.env.VITE_API_URL || ''

type RenewalStep = 'none' | 'select-period' | 'request-sent' | 'enter-code' | 'activated'

export default function LoginPage() {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const { setAuthenticated, refreshUser } = useAuthStore()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  // Subscription state
  const [subscriptionExpired, setSubscriptionExpired] = useState(false)
  const [renewalStep, setRenewalStep] = useState<RenewalStep>('none')
  const [selectedPeriod, setSelectedPeriod] = useState<number>(3)
  const [contactEmail, setContactEmail] = useState('')
  const [requestCode, setRequestCode] = useState<string | null>(null)
  const [activationCode, setActivationCode] = useState('')
  const [renewLoading, setRenewLoading] = useState(false)
  const [renewError, setRenewError] = useState<string | null>(null)

  // Check subscription status on mount or when redirected
  useEffect(() => {
    const reason = searchParams.get('reason')
    if (reason === 'subscription_expired') {
      setSubscriptionExpired(true)
      setRenewalStep('select-period')
    } else {
      // Check subscription status on every load
      axios.get(`${API_URL}/api/v1/auth/subscription-status`)
        .then(({ data }) => {
          if (data.is_expired) {
            setSubscriptionExpired(true)
          }
        })
        .catch(() => { /* ignore */ })
    }
  }, [searchParams])

  const clearError = () => setError(null)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setLoading(true)
    try {
      const { data } = await authApi.login({ email, password })
      sessionStorage.setItem('access_token', data.access_token)
      sessionStorage.setItem('refresh_token', data.refresh_token)
      setAuthenticated(true)
      await refreshUser()
      toast.success('Login successful')
      navigate('/')
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
        'Login failed. Please try again.'
      setError(msg)
    } finally {
      setLoading(false)
    }
  }

  const handleRenewRequest = async () => {
    if (!contactEmail) {
      setRenewError('Please enter your email address.')
      return
    }
    setRenewLoading(true)
    setRenewError(null)
    try {
      const { data } = await axios.post(`${API_URL}/api/v1/auth/renew-request`, {
        period_months: selectedPeriod,
        contact_email: contactEmail,
      })
      setRequestCode(data.request_code)
      setRenewalStep('request-sent')
    } catch {
      setRenewError('Failed to submit renewal request. Please try again.')
    } finally {
      setRenewLoading(false)
    }
  }

  const handleActivate = async () => {
    const code = activationCode.trim().toUpperCase()
    if (code.length !== 19) {
      setRenewError('Please enter a valid 16-digit code (XXXX-XXXX-XXXX-XXXX).')
      return
    }
    setRenewLoading(true)
    setRenewError(null)
    try {
      await axios.post(`${API_URL}/api/v1/auth/activate`, { code })
      setRenewalStep('activated')
      setSubscriptionExpired(false)
      toast.success('Subscription renewed successfully!')
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
        'Invalid or already used activation code.'
      setRenewError(msg)
    } finally {
      setRenewLoading(false)
    }
  }

  // Format activation code input as XXXX-XXXX-XXXX-XXXX
  const handleCodeInput = (value: string) => {
    const raw = value.replace(/[^A-Za-z0-9]/g, '').toUpperCase().slice(0, 16)
    const parts = []
    for (let i = 0; i < raw.length; i += 4) {
      parts.push(raw.slice(i, i + 4))
    }
    setActivationCode(parts.join('-'))
  }

  const periodLabels: Record<number, string> = { 3: '3 Months', 6: '6 Months', 12: '1 Year' }

  return (
    <div>
      <h2 className="text-xl font-semibold text-v-text mb-1">Welcome back</h2>
      <p className="text-sm text-v-muted mb-6">Sign in to your account</p>

      {/* Subscription expired banner */}
      {subscriptionExpired && renewalStep !== 'activated' && (
        <div className="mb-4 px-4 py-3 rounded-lg bg-orange-50 border border-orange-200 text-orange-800">
          <p className="text-sm font-medium mb-1">Subscription Expired</p>
          <p className="text-xs leading-relaxed">
            Your NEXORA subscription has expired. Please contact OpEx360 AI to renew the service,
            or use the renewal options below.
          </p>
        </div>
      )}

      {/* Activated success banner */}
      {renewalStep === 'activated' && (
        <div className="mb-4 px-4 py-3 rounded-lg bg-green-50 border border-green-200 text-green-800">
          <div className="flex items-center gap-2">
            <CheckCircle2 size={16} />
            <p className="text-sm font-medium">Subscription Renewed!</p>
          </div>
          <p className="text-xs mt-1">You can now sign in to your account.</p>
        </div>
      )}

      {/* Renewal flow */}
      {subscriptionExpired && renewalStep !== 'none' && renewalStep !== 'activated' && (
        <div className="mb-4 p-4 rounded-lg bg-white border border-gray-200 space-y-4">
          {/* Step 1: Select period */}
          {renewalStep === 'select-period' && (
            <>
              <p className="text-sm font-medium text-gray-700">Request Renewal</p>
              <div className="flex gap-2">
                {[3, 6, 12].map(p => (
                  <button
                    key={p}
                    onClick={() => setSelectedPeriod(p)}
                    className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors ${
                      selectedPeriod === p
                        ? 'bg-blue-50 border-blue-300 text-blue-700'
                        : 'border-gray-200 text-gray-600 hover:border-gray-300'
                    }`}
                  >
                    {periodLabels[p]}
                  </button>
                ))}
              </div>
              <div>
                <label className="block text-xs text-gray-500 mb-1">Your contact email</label>
                <input
                  type="email"
                  value={contactEmail}
                  onChange={e => { setContactEmail(e.target.value); setRenewError(null) }}
                  placeholder="your@email.com"
                  className="input-field text-sm"
                />
              </div>
              {renewError && <p className="text-xs text-red-600">{renewError}</p>}
              <div className="flex gap-2">
                <button
                  onClick={handleRenewRequest}
                  disabled={renewLoading}
                  className="flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-medium bg-blue-600 text-white hover:bg-blue-700 disabled:opacity-50"
                >
                  <Send size={12} />
                  {renewLoading ? 'Submitting...' : 'Submit Request'}
                </button>
                <button
                  onClick={() => setRenewalStep('enter-code')}
                  className="flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-medium border border-gray-200 text-gray-600 hover:border-gray-300"
                >
                  <KeyRound size={12} />
                  I have a code
                </button>
              </div>
            </>
          )}

          {/* Step 2: Request sent */}
          {renewalStep === 'request-sent' && (
            <>
              <div className="flex items-center gap-2 text-green-700">
                <CheckCircle2 size={16} />
                <p className="text-sm font-medium">Request Submitted</p>
              </div>
              <p className="text-xs text-gray-600">
                An email has been sent to our support team. Your request code is:
              </p>
              <div className="px-3 py-2 rounded-lg bg-gray-50 border border-gray-200 font-mono text-sm text-center font-bold tracking-wider">
                {requestCode}
              </div>
              <p className="text-xs text-gray-500">
                Once processed, you will receive a 16-digit activation code to enter below.
              </p>
              <button
                onClick={() => setRenewalStep('enter-code')}
                className="flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-medium bg-blue-600 text-white hover:bg-blue-700"
              >
                <KeyRound size={12} />
                Enter Activation Code
              </button>
            </>
          )}

          {/* Step 3: Enter activation code */}
          {renewalStep === 'enter-code' && (
            <>
              <p className="text-sm font-medium text-gray-700">Enter Activation Code</p>
              <div>
                <input
                  type="text"
                  value={activationCode}
                  onChange={e => { handleCodeInput(e.target.value); setRenewError(null) }}
                  placeholder="XXXX-XXXX-XXXX-XXXX"
                  className="input-field text-center font-mono text-lg tracking-widest"
                  maxLength={19}
                />
              </div>
              {renewError && <p className="text-xs text-red-600">{renewError}</p>}
              <div className="flex gap-2">
                <button
                  onClick={handleActivate}
                  disabled={renewLoading || activationCode.length < 19}
                  className="flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-medium bg-green-600 text-white hover:bg-green-700 disabled:opacity-50"
                >
                  <CheckCircle2 size={12} />
                  {renewLoading ? 'Activating...' : 'Activate'}
                </button>
                <button
                  onClick={() => setRenewalStep('select-period')}
                  className="px-3 py-1.5 rounded-lg text-xs font-medium border border-gray-200 text-gray-600 hover:border-gray-300"
                >
                  Back to request
                </button>
              </div>
            </>
          )}
        </div>
      )}

      {/* Inline error banner */}
      {error && (
        <div className="flex items-start gap-2.5 mb-4 px-3 py-2.5 rounded-lg bg-red-50 border border-red-200 text-red-700">
          <AlertCircle size={16} className="flex-shrink-0 mt-0.5" />
          <p className="text-sm leading-snug">{error}</p>
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label className="block text-sm text-v-muted mb-1.5">Email</label>
          <input
            type="email"
            value={email}
            onChange={(e) => { setEmail(e.target.value); clearError() }}
            placeholder="you@company.com"
            className="input-field"
            required
          />
        </div>

        <div>
          <label className="block text-sm text-v-muted mb-1.5">Password</label>
          <div className="relative">
            <input
              type={showPassword ? 'text' : 'password'}
              value={password}
              onChange={(e) => { setPassword(e.target.value); clearError() }}
              placeholder="Enter your password"
              className={`input-field pr-10 ${error ? 'border-red-400 focus:border-red-400' : ''}`}
              required
            />
            <button
              type="button"
              onClick={() => setShowPassword(!showPassword)}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-v-muted hover:text-v-text"
            >
              {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
            </button>
          </div>
        </div>

        <div className="flex justify-end">
          <Link to="/forgot-password" className="text-sm text-v-blue hover:underline">
            Forgot password?
          </Link>
        </div>

        <button type="submit" className="btn-primary w-full" disabled={loading}>
          {loading ? 'Signing in...' : 'Sign In'}
        </button>
      </form>

      <p className="text-sm text-v-muted text-center mt-6">
        Don&apos;t have an account?{' '}
        <Link to="/register" className="text-v-blue hover:underline">
          Sign up
        </Link>
      </p>
    </div>
  )
}
