import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Activity,
  Database,
  FlaskConical,
  FileText,
  Bot,
  ChevronRight,
  ChevronLeft,
  X,
  Sparkles,
} from 'lucide-react'

const ONBOARDING_KEY = 'nexora-onboarding-done'

const steps = [
  {
    icon: <Sparkles size={32} className="text-v-blue" />,
    title: 'Welcome to NEXORA',
    description:
      'Your AI-powered vibration analysis platform for predictive maintenance and bearing condition monitoring.',
    action: null,
  },
  {
    icon: <Database size={32} className="text-v-purple" />,
    title: '1. Add Equipment & Upload Data',
    description:
      'Start by registering your equipment in the Equipment section, then upload vibration data files (CSV, MAT) in Data Management.',
    action: '/equipment',
  },
  {
    icon: <FlaskConical size={32} className="text-v-green" />,
    title: '2. Run Bearing Analysis',
    description:
      'Select your equipment, pick a date range, and run automated bearing fault diagnosis with AI-powered scoring.',
    action: '/analysis/new',
  },
  {
    icon: <FileText size={32} className="text-v-orange" />,
    title: '3. Generate Reports',
    description:
      'Generate detailed PDF reports with observations, fault analysis, recommendations, and annotated spectral plots.',
    action: '/reports',
  },
  {
    icon: <Bot size={32} className="text-v-blue" />,
    title: '4. Ask the AI Agent',
    description:
      'Chat with our AI assistant about bearing conditions, analysis results, and maintenance strategies. It learns from your data.',
    action: '/ai-agent',
  },
  {
    icon: <Activity size={32} className="text-v-green" />,
    title: 'You\'re All Set!',
    description:
      'Explore Time & FFT plots, spectrograms, waterfall charts, and kurtograms in the Plots section. Happy monitoring!',
    action: '/',
  },
]

export default function OnboardingWizard() {
  const navigate = useNavigate()
  const [step, setStep] = useState(0)
  const [visible, setVisible] = useState(() => {
    return !localStorage.getItem(ONBOARDING_KEY)
  })

  if (!visible) return null

  const current = steps[step]
  const isLast = step === steps.length - 1

  const dismiss = () => {
    localStorage.setItem(ONBOARDING_KEY, 'true')
    setVisible(false)
  }

  const handleFinish = () => {
    dismiss()
    if (current.action) navigate(current.action)
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      <div className="absolute inset-0 bg-black/60" onClick={dismiss} />
      <div className="relative bg-v-panel border border-v-grid/40 rounded-2xl w-full max-w-lg mx-4 overflow-hidden shadow-2xl">
        {/* Close */}
        <button
          onClick={dismiss}
          className="absolute top-4 right-4 p-1.5 rounded-lg text-v-muted hover:text-v-text hover:bg-v-grid/20 transition-colors z-10"
        >
          <X size={18} />
        </button>

        {/* Content */}
        <div className="p-8 text-center">
          <div className="w-16 h-16 rounded-2xl bg-v-grid/20 flex items-center justify-center mx-auto mb-5">
            {current.icon}
          </div>
          <h2 className="text-xl font-bold text-v-text mb-3">{current.title}</h2>
          <p className="text-sm text-v-muted leading-relaxed max-w-sm mx-auto">
            {current.description}
          </p>
        </div>

        {/* Progress dots */}
        <div className="flex items-center justify-center gap-1.5 pb-4">
          {steps.map((_, i) => (
            <div
              key={i}
              className={`w-2 h-2 rounded-full transition-colors ${
                i === step ? 'bg-v-blue' : 'bg-v-grid/50'
              }`}
            />
          ))}
        </div>

        {/* Actions */}
        <div className="flex items-center justify-between px-6 py-4 border-t border-v-grid/30">
          <button
            onClick={() => setStep(Math.max(0, step - 1))}
            disabled={step === 0}
            className="flex items-center gap-1 text-sm text-v-muted hover:text-v-text disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
          >
            <ChevronLeft size={16} />
            Back
          </button>

          <div className="flex gap-2">
            <button
              onClick={dismiss}
              className="text-sm text-v-muted hover:text-v-text px-3 py-1.5"
            >
              Skip
            </button>
            {isLast ? (
              <button
                onClick={handleFinish}
                className="btn-primary text-sm px-5 py-1.5"
              >
                Get Started
              </button>
            ) : (
              <button
                onClick={() => setStep(step + 1)}
                className="btn-primary text-sm px-4 py-1.5 flex items-center gap-1"
              >
                Next
                <ChevronRight size={16} />
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
