import { useCallback, useMemo, useSyncExternalStore, type ReactNode } from 'react'
import { authApi } from '../api/endpoints'
import type { TokenResponse } from '../api/types'
import { AuthContext, type AuthState } from './context'
import { tokenStore } from './tokenStore'

export function AuthProvider({ children }: { children: ReactNode }) {
  const session = useSyncExternalStore(tokenStore.subscribe, tokenStore.get, () => null)

  const adopt = useCallback((s: TokenResponse) => {
    tokenStore.set(s)
    return s
  }, [])

  const value = useMemo<AuthState>(
    () => ({
      session,
      user: session?.user ?? null,
      isGuest: session?.user.is_demo ?? false,
      login: async (email, password) => adopt(await authApi.login({ email, password })),
      register: async (email, password, displayName) => adopt(await authApi.register({ email, password, display_name: displayName })),
      startGuest: async () => adopt(await authApi.demo()),
      logout: () => tokenStore.clear(),
    }),
    [session, adopt],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
