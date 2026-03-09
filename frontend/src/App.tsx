import { useEffect } from 'react'
import { Routes, Route } from 'react-router-dom'
import MainLayout from './components/layout/MainLayout'
import AuthLayout from './components/layout/AuthLayout'
import ProtectedRoute from './components/common/ProtectedRoute'
import ErrorBoundary from './components/common/ErrorBoundary'
import LoginPage from './pages/auth/LoginPage'
import RegisterPage from './pages/auth/RegisterPage'
import VerifyEmailPage from './pages/auth/VerifyEmailPage'
import ForgotPasswordPage from './pages/auth/ForgotPasswordPage'
import ResetPasswordPage from './pages/auth/ResetPasswordPage'
import DashboardPage from './pages/DashboardPage'
import EquipmentPage from './pages/EquipmentPage'
import DataManagementPage from './pages/data/DataManagementPage'
import DataUploadPage from './pages/data/DataUploadPage'
import NewAnalysisPage from './pages/analysis/NewAnalysisPage'
import AnalysisHistoryPage from './pages/analysis/AnalysisHistoryPage'
import AnalysisResultPage from './pages/analysis/AnalysisResultPage'
import TimeFftPage from './pages/plots/TimeFftPage'
import SpectrogramPage from './pages/plots/SpectrogramPage'
import WaterfallPage from './pages/plots/WaterfallPage'
import KurtogramPage from './pages/plots/KurtogramPage'
import ReportsListPage from './pages/reports/ReportsListPage'
import AiChatPage from './pages/ai/AiChatPage'
import ProfilePage from './pages/ProfilePage'
import SettingsPage from './pages/SettingsPage'
import NotificationsPage from './pages/NotificationsPage'
import AnalysisComparePage from './pages/analysis/AnalysisComparePage'
import AuditLogPage from './pages/admin/AuditLogPage'
import UserManagementPage from './pages/admin/UserManagementPage'
import AdminAccessRequestsPage from './pages/admin/AdminAccessRequestsPage'
import HelpPage from './pages/HelpPage'
import NotFoundPage from './pages/NotFoundPage'
import DeveloperPage from './pages/developer/DeveloperPage'
import { useUiStore } from '@/stores/uiStore'
import { useAuthStore } from '@/stores/authStore'
import { useSessionTimeout } from '@/hooks/useSessionTimeout'

export default function App() {
  const theme = useUiStore((state) => state.theme)
  const { refreshUser } = useAuthStore()

  // Session timeout — auto-logout after 30 min of inactivity
  useSessionTimeout()

  // Fetch user data on app mount if token exists
  useEffect(() => {
    const token = sessionStorage.getItem('access_token')
    if (token) {
      refreshUser().catch(() => {
        // If refresh fails, tokens are invalid - they'll be cleared by refreshUser
      })
    }
  }, [refreshUser])

  useEffect(() => {
    if (typeof document === 'undefined') return
    document.documentElement.dataset.theme = theme
  }, [theme])

  return (
    <ErrorBoundary>
      <Routes>
        {/* Public auth routes */}
        <Route element={<AuthLayout />}>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/verify-email" element={<VerifyEmailPage />} />
          <Route path="/forgot-password" element={<ForgotPasswordPage />} />
          <Route path="/reset-password" element={<ResetPasswordPage />} />
        </Route>

        {/* Protected routes */}
        <Route element={<ProtectedRoute />}>
          <Route element={<MainLayout />}>
            <Route path="/" element={<DashboardPage />} />
            <Route path="/equipment" element={<EquipmentPage />} />
            <Route path="/data-management" element={<DataManagementPage />} />
            <Route path="/data-management/upload" element={<DataUploadPage />} />
            {/* Analysis routes */}
            <Route path="/analysis/new" element={<NewAnalysisPage />} />
            <Route path="/analysis/history" element={<AnalysisHistoryPage />} />
            <Route path="/analysis/:id" element={<AnalysisResultPage />} />
            {/* Plot routes */}
            <Route path="/plots/time-fft" element={<TimeFftPage />} />
            <Route path="/plots/spectrogram" element={<SpectrogramPage />} />
            <Route path="/plots/waterfall" element={<WaterfallPage />} />
            <Route path="/plots/kurtogram" element={<KurtogramPage />} />
            {/* Reports */}
            <Route path="/reports" element={<ReportsListPage />} />
            {/* AI Agent */}
            <Route path="/ai-agent" element={<AiChatPage />} />
            {/* Profile & Settings */}
            <Route path="/profile" element={<ProfilePage />} />
            <Route path="/settings" element={<SettingsPage />} />
            {/* Notifications */}
            <Route path="/notifications" element={<NotificationsPage />} />
            {/* Analysis Compare */}
            <Route path="/analysis/compare" element={<AnalysisComparePage />} />
            {/* Help */}
            <Route path="/help" element={<HelpPage />} />
            {/* Admin */}
            <Route path="/admin/audit-log" element={<AuditLogPage />} />
            <Route path="/admin/users" element={<UserManagementPage />} />
            <Route path="/admin/access-requests" element={<AdminAccessRequestsPage />} />
            <Route path="/developer" element={<DeveloperPage />} />
          </Route>
        </Route>

        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </ErrorBoundary>
  )
}
