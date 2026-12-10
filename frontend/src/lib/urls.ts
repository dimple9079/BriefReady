import { config } from '../config/env'

/** Absolute URL of the frontend's read-only shared view for a share-link token. */
export function sharedViewUrl(token: string): string {
  const base = `${window.location.origin}${import.meta.env.BASE_URL.replace(/\/$/, '')}`
  return config.routerMode === 'hash' ? `${base}/#/shared/${token}` : `${base}/shared/${token}`
}
