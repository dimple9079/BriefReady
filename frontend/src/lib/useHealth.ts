import { systemApi } from '../api/endpoints'
import type { HealthOut } from '../api/types'
import { useAsync } from './useAsync'

let cached: Promise<HealthOut> | null = null

/** Backend health, fetched once per page load. Used to decide whether to offer the optional AI step. */
export function useHealth() {
  return useAsync(() => {
    cached ??= systemApi.health().catch((e: unknown) => {
      cached = null
      throw e
    })
    return cached
  }, [])
}
