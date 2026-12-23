import { useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, session } from '../api/client'
import { AuthContext } from './context'

export function AuthProvider({ children }: { children: ReactNode }) {
  const client = useQueryClient()
  const [isLoggedIn, setLoggedIn] = useState(() => session.get() !== null)

  const logout = useCallback(() => {
    session.clear()
    client.clear() // the next user must never see cached data
    setLoggedIn(false)
  }, [client])

  useEffect(() => session.onExpired(logout), [logout])

  const auth = useMemo(() => {
    const login = async (email: string, password: string) => {
      const form = new URLSearchParams({ username: email, password })
      const { access_token } = await api.post<{ access_token: string }>('/auth/login', form)
      session.set(access_token)
      setLoggedIn(true)
    }
    const register = async (fullName: string, email: string, password: string) => {
      await api.post('/auth/register', { full_name: fullName, email, password })
      await login(email, password)
    }
    return { isLoggedIn, login, register, logout }
  }, [isLoggedIn, logout])

  return <AuthContext value={auth}>{children}</AuthContext>
}
