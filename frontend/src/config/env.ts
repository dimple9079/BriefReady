/** Centralised runtime configuration. Every value comes from Vite env variables; nothing secret lives here. */
const rawBase = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000'

export const config = {
  apiBaseUrl: rawBase.replace(/\/+$/, ''),
  routerMode: import.meta.env.VITE_ROUTER_MODE === 'hash' ? 'hash' : 'browser',
  tokenStorage: import.meta.env.VITE_TOKEN_STORAGE === 'memory' ? 'memory' : 'local',
} as const
