import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Eye, EyeOff, Check, X } from 'lucide-react'
import { authApi } from '@/services/authApi'
import toast from 'react-hot-toast'

const PASSWORD_RULES = [
  { label: 'At least 8 characters', test: (p: string) => p.length >= 8 },
  { label: 'One uppercase letter', test: (p: string) => /[A-Z]/.test(p) },
  { label: 'One number', test: (p: string) => /\d/.test(p) },
  { label: 'One special character', test: (p: string) => /[!@#$%^&*(),.?":{}|<>]/.test(p) },
]

export default function RegisterPage() {
  const navigate = useNavigate()
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [phone, setPhone] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [requestedRole, setRequestedRole] = useState('viewer')
  const [justification, setJustification] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [loading, setLoading] = useState(false)

  const allRulesPass = PASSWORD_RULES.every((r) => r.test(password))
  const passwordsMatch = password === confirmPassword && confirmPassword.length > 0

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!allRulesPass || !passwordsMatch) return

    setLoading(true)
    try {
      await authApi.register({
        email,
        password,
        full_name: fullName,
        phone,
        requested_role: requestedRole,
        justification,
      })
      toast.success('Registration submitted! An admin will review your request.')
      navigate('/verify-email', { state: { email } })
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
        'Registration failed'
      toast.error(msg)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div>
      <h2 className="text-xl font-semibold text-v-text mb-1">Create an account</h2>
      <p className="text-sm text-v-muted mb-6">Get started with NEXORA</p>

      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label className="block text-sm text-v-muted mb-1.5">Full Name</label>
          <input
            type="text"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            placeholder="Your Name"
            className="input-field"
            required
          />
        </div>

        <div>
          <label className="block text-sm text-v-muted mb-1.5">Email</label>
          <input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@company.com"
            className="input-field"
            required
          />
        </div>

        <div>
          <label className="block text-sm text-v-muted mb-1.5">Phone (Optional)</label>
          <input
            type="tel"
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            placeholder="+1 (555) 000-0000"
            className="input-field"
          />
        </div>

        <div>
          <label className="block text-sm text-v-muted mb-1.5">Requested Access Level</label>
          <select
            value={requestedRole}
            onChange={(e) => setRequestedRole(e.target.value)}
            className="input-field"
          >
            <option value="viewer">Viewer (Read-only access)</option>
            <option value="engineer">Engineer (Upload & analyze data)</option>
            <option value="admin">Admin (Full system access)</option>
          </select>
          <p className="text-xs text-v-muted mt-1">
            An admin will review your request before granting access
          </p>
        </div>

        <div>
          <label className="block text-sm text-v-muted mb-1.5">
            Why do you need this access? (Optional)
          </label>
          <textarea
            value={justification}
            onChange={(e) => setJustification(e.target.value)}
            placeholder="Briefly explain your role and why you need this level of access..."
            className="input-field min-h-[80px] resize-none"
            maxLength={500}
          />
          <p className="text-xs text-v-muted mt-1">
            {justification.length}/500 characters
          </p>
        </div>

        <div>
          <label className="block text-sm text-v-muted mb-1.5">Password</label>
          <div className="relative">
            <input
              type={showPassword ? 'text' : 'password'}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Create a strong password"
              className="input-field pr-10"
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

          {/* Password strength */}
          {password.length > 0 && (
            <div className="mt-2 space-y-1">
              {PASSWORD_RULES.map((rule) => (
                <div key={rule.label} className="flex items-center gap-2 text-xs">
                  {rule.test(password) ? (
                    <Check size={12} className="text-v-green" />
                  ) : (
                    <X size={12} className="text-v-red" />
                  )}
                  <span className={rule.test(password) ? 'text-v-green' : 'text-v-muted'}>
                    {rule.label}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div>
          <label className="block text-sm text-v-muted mb-1.5">Confirm Password</label>
          <input
            type="password"
            value={confirmPassword}
            onChange={(e) => setConfirmPassword(e.target.value)}
            placeholder="Confirm your password"
            className="input-field"
            required
          />
          {confirmPassword.length > 0 && !passwordsMatch && (
            <p className="text-xs text-v-red mt-1">Passwords do not match</p>
          )}
        </div>

        <button
          type="submit"
          className="btn-primary w-full"
          disabled={loading || !allRulesPass || !passwordsMatch}
        >
          {loading ? 'Creating account...' : 'Create Account'}
        </button>
      </form>

      <p className="text-sm text-v-muted text-center mt-6">
        Already have an account?{' '}
        <Link to="/login" className="text-v-blue hover:underline">
          Sign in
        </Link>
      </p>
    </div>
  )
}
