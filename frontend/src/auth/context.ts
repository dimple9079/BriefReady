import { createContext, useContext } from 'react'
import type { TokenResponse, UserOut } from '../api/types'

export interface AuthState {
  session: TokenResponse | null
  user: UserOut | null
  /** Passwordless guest workspace created by POST /api/v1/auth/demo. */
  isGuest: boolean
  login: (email: string, password: string) => Promise<TokenResponse>
  register: (email: string, password: string, displayName: string) => Promise<TokenResponse>
  startGuest: () => Promise<TokenResponse>
  logout: () => void
}

export const AuthContext = createContext<AuthState | null>(null)

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside <AuthProvider>')
  return ctx
}
