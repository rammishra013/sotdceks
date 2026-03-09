import {
  HelpCircle,
  Database,
  FlaskConical,
  FileText,
  Bot,
  BarChart3,
  Settings2,
  Upload,
  Keyboard,
} from 'lucide-react'

const sections = [
  {
    icon: <Database size={20} className="text-v-purple" />,
    title: 'Equipment Setup',
    items: [
      'Navigate to Equipment to add plants, machines, drive ends, and sensors.',
      'Each piece of equipment needs at least one sensor to upload vibration data.',
      'Use bearing configuration (BPFO, BPFI, BSF, FTF) for accurate fault frequency analysis.',
    ],
  },
  {
    icon: <Upload size={20} className="text-v-blue" />,
    title: 'Data Upload',
    items: [
      'Go to Data Management > Upload to import vibration files (CSV, MAT).',
      'Files should contain time-domain acceleration data with a known sampling rate.',
      'Multiple files can be uploaded for different timestamps to enable trend analysis.',
    ],
  },
  {
    icon: <FlaskConical size={20} className="text-v-green" />,
    title: 'Running Analysis',
    items: [
      'Start a New Analysis by selecting equipment and a date range.',
      'The system performs automated bearing fault diagnosis using envelope analysis.',
      'Results include bearing assessment scores, fault diagnosis, and condition staging (1-4).',
    ],
  },
  {
    icon: <BarChart3 size={20} className="text-v-orange" />,
    title: 'Visualization Plots',
    items: [
      'Time & FFT: View time-domain waveforms and frequency spectrums.',
      'Spectrogram: Time-frequency representation for transient detection.',
      'Waterfall: 3D frequency evolution over time.',
      'Kurtogram: Optimal band selection for fault frequency isolation.',
    ],
  },
  {
    icon: <FileText size={20} className="text-v-blue" />,
    title: 'Reports',
    items: [
      'Generate PDF reports from completed analyses with one click.',
      'Reports include AI-generated observations, analysis, and recommendations.',
      'Reports contain annotated FFT spectrums, kurtogram heatmaps, and comparison charts.',
    ],
  },
  {
    icon: <Bot size={20} className="text-v-purple" />,
    title: 'AI Agent',
    items: [
      'Ask questions about bearing conditions, fault diagnosis, or maintenance strategies.',
      'The AI learns from your uploaded documents and analysis results.',
      'Admins can upload knowledge base documents (PDF, DOCX, CSV, TXT) to improve answers.',
    ],
  },
  {
    icon: <Settings2 size={20} className="text-v-muted" />,
    title: 'Account & Settings',
    items: [
      'Update your profile and change password from the Profile page.',
      'Toggle dark/light mode from the header or Settings page.',
      'Session auto-locks after 30 minutes of inactivity for security.',
    ],
  },
  {
    icon: <Keyboard size={20} className="text-v-muted" />,
    title: 'Keyboard Shortcuts',
    items: [
      '⌘K / Ctrl+K — Open global search.',
      '? — Show keyboard shortcuts modal.',
      'Esc — Close any open modal or search.',
    ],
  },
]

export default function HelpPage() {
  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-2xl font-bold text-v-text flex items-center gap-2">
          <HelpCircle className="w-6 h-6 text-v-blue" />
          Help & Documentation
        </h1>
        <p className="text-v-muted mt-1">
          Learn how to use NEXORA for bearing condition monitoring and predictive maintenance.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {sections.map((section) => (
          <div key={section.title} className="card">
            <div className="flex items-center gap-3 mb-3">
              <div className="w-9 h-9 rounded-lg bg-v-grid/20 flex items-center justify-center">
                {section.icon}
              </div>
              <h2 className="text-sm font-semibold text-v-text">{section.title}</h2>
            </div>
            <ul className="space-y-2">
              {section.items.map((item, i) => (
                <li key={i} className="text-xs text-v-muted leading-relaxed flex gap-2">
                  <span className="text-v-grid mt-0.5">•</span>
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
    </div>
  )
}
