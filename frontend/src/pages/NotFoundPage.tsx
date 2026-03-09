import { useNavigate } from 'react-router-dom'
import { Home, ArrowLeft, SearchX } from 'lucide-react'

export default function NotFoundPage() {
  const navigate = useNavigate()

  return (
    <div className="min-h-screen bg-v-bg flex items-center justify-center px-4">
      <div className="text-center max-w-md">
        <div className="w-20 h-20 rounded-2xl bg-v-orange/10 flex items-center justify-center mx-auto mb-6">
          <SearchX size={40} className="text-v-orange" />
        </div>
        <h1 className="text-6xl font-bold text-v-text mb-2">404</h1>
        <h2 className="text-xl font-semibold text-v-text mb-3">Page not found</h2>
        <p className="text-v-muted text-sm mb-8">
          The page you're looking for doesn't exist or has been moved.
        </p>
        <div className="flex items-center justify-center gap-3">
          <button
            onClick={() => navigate(-1)}
            className="px-4 py-2.5 rounded-lg text-sm font-medium bg-v-panel text-v-text border border-v-grid/30 hover:bg-v-grid/20 transition-colors flex items-center gap-2"
          >
            <ArrowLeft size={16} />
            Go Back
          </button>
          <button
            onClick={() => navigate('/')}
            className="btn-primary px-4 py-2.5 text-sm flex items-center gap-2"
          >
            <Home size={16} />
            Dashboard
          </button>
        </div>
      </div>
    </div>
  )
}
