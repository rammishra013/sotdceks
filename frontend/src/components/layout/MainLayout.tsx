import { useState } from 'react'
import { Outlet } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { AlertTriangle, X } from 'lucide-react'
import Sidebar from './Sidebar'
import Header from './Header'
import Footer from './Footer'
import Breadcrumb from '../common/Breadcrumb'
import KeyboardShortcutsModal from '../common/KeyboardShortcutsModal'
import OnboardingWizard from '../common/OnboardingWizard'
import { useUiStore } from '@/stores/uiStore'
import { useAuthStore } from '@/stores/authStore'
import api from '@/services/api'

interface SubStatusPublic {
  is_expired: boolean
  expiry_date: string | null
}

const EXPIRING_SOON_DAYS = 20

export default function MainLayout() {
  const { sidebarOpen } = useUiStore()
  const { user } = useAuthStore()
  const [bannerDismissed, setBannerDismissed] = useState(false)

  const isAdmin = user?.roles?.includes('admin')

  // Fetch subscription status for admin users (cached 1 hour)
  const { data: subStatus } = useQuery<SubStatusPublic>({
    queryKey: ['subscription-status-banner'],
    queryFn: () => api.get('/auth/subscription-status').then(r => r.data),
    enabled: !!isAdmin,
    staleTime: 60 * 60 * 1000, // 1 hour
    retry: false,
  })

  // Compute whether we should show the banner
  let showBanner = false
  let bannerExpired = false
  let expiryDate = ''

  if (isAdmin && !bannerDismissed && subStatus?.expiry_date) {
    const expiry = new Date(subStatus.expiry_date)
    expiryDate = expiry.toLocaleDateString('en-US', { year: 'numeric', month: 'long', day: 'numeric' })
    const daysRemaining = Math.ceil((expiry.getTime() - Date.now()) / (1000 * 60 * 60 * 24))

    if (subStatus.is_expired) {
      showBanner = true
      bannerExpired = true
    } else if (daysRemaining <= EXPIRING_SOON_DAYS) {
      showBanner = true
    }
  }

  return (
    <div className="min-h-screen bg-v-bg flex flex-col">
      <Sidebar />
      <div className={`flex-1 flex flex-col transition-all duration-200 ${sidebarOpen ? 'lg:ml-64' : 'ml-0'}`}>
        <Header />

        {/* Subscription expiry warning banner for admins */}
        {showBanner && (
          <div className="mx-6 mt-4 mb-0 px-4 py-3 rounded-lg bg-amber-50 border border-amber-200 flex items-start gap-3">
            <AlertTriangle size={16} className="text-amber-600 flex-shrink-0 mt-0.5" />
            <div className="flex-1">
              <p className="text-sm font-medium text-amber-800">
                {bannerExpired
                  ? 'Your subscription has expired.'
                  : `Your subscription expires on ${expiryDate}.`}
              </p>
              <p className="text-xs text-amber-700 mt-0.5">
                Contact OpEx360 AI to extend your usage.
              </p>
            </div>
            <button
              onClick={() => setBannerDismissed(true)}
              className="text-amber-400 hover:text-amber-600 flex-shrink-0"
            >
              <X size={16} />
            </button>
          </div>
        )}

        <main className="flex-1 p-6">
          <Breadcrumb />
          <Outlet />
        </main>
        <Footer />
      </div>
      <KeyboardShortcutsModal />
      <OnboardingWizard />
    </div>
  )
}
