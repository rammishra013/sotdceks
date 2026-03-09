import api from './api'

export const authApi = {
  register: (data: {
    email: string
    password: string
    full_name: string
    phone?: string
    requested_role: string
    justification?: string
  }) => api.post('/auth/register', data),

  verifyEmail: (data: { email: string; otp: string }) =>
    api.post('/auth/verify-email', data),

  resendOtp: (email: string) =>
    api.post('/auth/resend-otp', { email }),

  login: (data: { email: string; password: string }) =>
    api.post('/auth/login', data),

  logout: () => api.post('/auth/logout'),

  refresh: () => api.post('/auth/refresh'),

  forgotPassword: (email: string) =>
    api.post('/auth/forgot-password', { email }),

  resetPassword: (data: { email: string; otp: string; new_password: string }) =>
    api.post('/auth/reset-password', data),

  getMe: () => api.get('/auth/me'),

  updateMe: (data: { full_name?: string; phone?: string }) =>
    api.put('/auth/me', data),

  changePassword: (data: { current_password: string; new_password: string }) =>
    api.put('/auth/change-password', data),

  getSessions: () => api.get('/auth/sessions'),

  revokeSession: (sessionId: string) =>
    api.delete(`/auth/sessions/${sessionId}`),
}
