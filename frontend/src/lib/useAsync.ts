import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError, toApiError } from '../api/errors'

export interface AsyncState<T> {
  data: T | null
  error: ApiError | null
  loading: boolean
  reload: () => Promise<void>
  setData: (updater: T | ((prev: T | null) => T)) => void
}

/** Load data on mount (and whenever `deps` change), with consistent loading / error state. */
export function useAsync<T>(fn: () => Promise<T>, deps: unknown[]): AsyncState<T> {
  const [data, setDataState] = useState<T | null>(null)
  const [error, setError] = useState<ApiError | null>(null)
  const [loading, setLoading] = useState(true)
  const seq = useRef(0)
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const run = useCallback(fn, deps)

  const reload = useCallback(async () => {
    const id = ++seq.current
    setLoading(true)
    setError(null)
    try {
      const result = await run()
      if (id === seq.current) setDataState(result)
    } catch (e) {
      if (id === seq.current) setError(await toApiError(e))
    } finally {
      if (id === seq.current) setLoading(false)
    }
  }, [run])

  useEffect(() => {
    void reload()
  }, [reload])

  const setData = useCallback((updater: T | ((prev: T | null) => T)) => {
    setDataState((prev) => (typeof updater === 'function' ? (updater as (p: T | null) => T)(prev) : updater))
  }, [])

  return { data, error, loading, reload, setData }
}

/** Run a user-triggered mutation with pending / error state. */
export function useAction<A extends unknown[], R>(fn: (...args: A) => Promise<R>, opts: { exclusive?: boolean } = {}) {
  const exclusive = opts.exclusive ?? false
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<ApiError | null>(null)
  // `exclusive`: synchronous in-flight guard — a second trigger while the first is pending (double click,
  // Enter + click) is ignored instead of sending a duplicate request. Off for per-row actions that may
  // legitimately overlap (e.g. ticking two checklist items).
  const inFlight = useRef(false)
  const run = useCallback(
    async (...args: A): Promise<R | undefined> => {
      if (exclusive && inFlight.current) return undefined
      inFlight.current = true
      setPending(true)
      setError(null)
      try {
        return await fn(...args)
      } catch (e) {
        setError(await toApiError(e))
        return undefined
      } finally {
        inFlight.current = false
        setPending(false)
      }
    },
    [fn, exclusive],
  )
  return { run, pending, error, clearError: () => setError(null) }
}
