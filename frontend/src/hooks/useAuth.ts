import { useQuery } from '@tanstack/react-query'
import { authApi } from '@/services/authApi'
import { useAuthStore } from '@/stores/authStore'
import { useEffect } from 'react'

export function useAuth() {
  const { user, isAuthenticated, setUser, logout } = useAuthStore()

  const { data, isLoading } = useQuery({
    queryKey: ['me'],
    queryFn: () => authApi.getMe().then((res) => res.data),
    enabled: isAuthenticated && !user,
    retry: false,
  })

  useEffect(() => {
    if (data) setUser(data)
  }, [data, setUser])

  return { user, isAuthenticated, isLoading, logout }
}
