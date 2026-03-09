export interface User {
  id: string
  email: string
  full_name: string
  is_active: boolean
  email_verified: boolean
  roles: string[]
  phone?: string
  profile_image_url?: string
  created_at: string
}

export interface TokenResponse {
  access_token: string
  refresh_token: string
  token_type: string
}
