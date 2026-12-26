import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { ApiError, api, tokenKey, type Session, type User } from './api'

type Auth = {
  user: User | null
  pending: boolean
  error: unknown
  retry: () => void
  signIn: (session: Session) => void
  signOut: () => Promise<void>
}

const AuthContext = createContext<Auth | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [pending, setPending] = useState(Boolean(localStorage.getItem(tokenKey)))
  const [error, setError] = useState<unknown>(null)
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    const token = localStorage.getItem(tokenKey)
    if (!token) return
    let active = true
    api<{ user: User }>('/auth/me').then(({ user }) => {
      if (active && token === localStorage.getItem(tokenKey)) setUser(user)
    }).catch((failure: unknown) => {
      if (!active || token !== localStorage.getItem(tokenKey)) return
      if (failure instanceof ApiError && failure.status === 401) localStorage.removeItem(tokenKey)
      else setError(failure)
    }).finally(() => { if (active) setPending(false) })
    return () => { active = false }
  }, [attempt])

  const value: Auth = {
    user, pending, error,
    retry() { setError(null); setPending(true); setAttempt(value => value + 1) },
    signIn(session) {
      localStorage.setItem(tokenKey, session.token)
      setUser(session.user)
    },
    async signOut() {
      try {
        await api('/auth/logout', { method: 'POST' })
      } catch (error) {
        if (!(error instanceof ApiError && error.status === 401)) throw error
      }
      localStorage.removeItem(tokenKey)
      setUser(null)
    },
  }
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const value = useContext(AuthContext)
  if (!value) throw new Error('AuthProvider is missing.')
  return value
}
