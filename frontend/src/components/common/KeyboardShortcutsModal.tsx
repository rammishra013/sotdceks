import { useEffect, useState } from 'react'
import { X, Keyboard } from 'lucide-react'

const shortcuts = [
  { keys: ['⌘', 'K'], description: 'Open search' },
  { keys: ['?'], description: 'Show keyboard shortcuts' },
  { keys: ['Esc'], description: 'Close modal / search' },
]

export default function KeyboardShortcutsModal() {
  const [open, setOpen] = useState(false)

  useEffect(() => {
    function handleKeyDown(e: KeyboardEvent) {
      const target = e.target as HTMLElement
      const isInput = target.tagName === 'INPUT' || target.tagName === 'TEXTAREA' || target.isContentEditable
      if (isInput) return

      if (e.key === '?') {
        e.preventDefault()
        setOpen(true)
      }
      if (e.key === 'Escape') {
        setOpen(false)
      }
    }
    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [])

  if (!open) return null

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      <div className="absolute inset-0 bg-black/50" onClick={() => setOpen(false)} />
      <div className="relative bg-v-panel border border-v-grid/40 rounded-2xl w-full max-w-sm mx-4 overflow-hidden shadow-xl">
        <div className="flex items-center justify-between px-5 py-4 border-b border-v-grid/30">
          <div className="flex items-center gap-2">
            <Keyboard size={18} className="text-v-blue" />
            <h2 className="text-sm font-semibold text-v-text">Keyboard Shortcuts</h2>
          </div>
          <button
            onClick={() => setOpen(false)}
            className="p-1.5 rounded-lg text-v-muted hover:text-v-text hover:bg-v-grid/20 transition-colors"
          >
            <X size={16} />
          </button>
        </div>
        <div className="p-5 space-y-3">
          {shortcuts.map((s) => (
            <div key={s.description} className="flex items-center justify-between">
              <span className="text-sm text-v-muted">{s.description}</span>
              <div className="flex items-center gap-1">
                {s.keys.map((key) => (
                  <kbd
                    key={key}
                    className="min-w-[28px] h-7 px-2 flex items-center justify-center rounded-md bg-v-bg border border-v-grid/40 text-xs font-medium text-v-text"
                  >
                    {key}
                  </kbd>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
