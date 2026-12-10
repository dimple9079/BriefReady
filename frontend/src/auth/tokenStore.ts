import { config } from '../config/env'
import type { TokenResponse } from '../api/types'

/**
 * Bearer token storage. "local" mode keeps the session across reloads; "memory" mode never touches web storage
 * (set VITE_TOKEN_STORAGE=memory for hosts that forbid it). See docs/DECISIONS.md D-019.
 */
const KEY = 'briefready.session'
let memory: TokenResponse | null = null
const listeners = new Set<() => void>()

function persistent(): boolean {
  return config.tokenStorage === 'local' && typeof window !== 'undefined' && 'localStorage' in window
}

export const tokenStore = {
  get(): TokenResponse | null {
    if (memory) return memory
    if (persistent()) {
      const raw = window.localStorage.getItem(KEY)
      if (raw) {
        try {
          memory = JSON.parse(raw) as TokenResponse
        } catch {
          window.localStorage.removeItem(KEY)
        }
      }
    }
    if (memory && new Date(memory.expires_at).getTime() <= Date.now()) {
      tokenStore.clear()
      return null
    }
    return memory
  },
  set(session: TokenResponse): void {
    memory = session
    if (persistent()) window.localStorage.setItem(KEY, JSON.stringify(session))
    listeners.forEach((l) => l())
  },
  clear(): void {
    memory = null
    if (persistent()) window.localStorage.removeItem(KEY)
    listeners.forEach((l) => l())
  },
  subscribe(listener: () => void): () => void {
    listeners.add(listener)
    return () => listeners.delete(listener)
  },
}
