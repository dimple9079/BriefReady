/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_BASE_URL?: string
  readonly VITE_ROUTER_MODE?: 'browser' | 'hash'
  readonly VITE_TOKEN_STORAGE?: 'local' | 'memory'
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
