import { isAxiosError } from 'axios'
import type { ErrorResponse } from './types'

/** Normalised error for every API failure. Mirrors the backend envelope `{error:{code,message,details,request_id}}`. */
export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly details: Record<string, unknown>[]
  readonly requestId: string | null

  constructor(opts: { status: number; code: string; message: string; details?: Record<string, unknown>[] | null; requestId?: string | null }) {
    super(opts.message)
    this.name = 'ApiError'
    this.status = opts.status
    this.code = opts.code
    this.details = opts.details ?? []
    this.requestId = opts.requestId ?? null
  }

  get isNetwork(): boolean {
    return this.status === 0
  }
}

function isEnvelope(data: unknown): data is ErrorResponse {
  if (typeof data !== 'object' || data === null || !('error' in data)) return false
  const err = (data as { error: unknown }).error
  return typeof err === 'object' && err !== null && 'code' in err && 'message' in err
}

async function readBlobJson(data: Blob): Promise<unknown> {
  try {
    return JSON.parse(await data.text()) as unknown
  } catch {
    return null
  }
}

/** Convert anything thrown by axios (or our own code) into an ApiError. */
export async function toApiError(e: unknown): Promise<ApiError> {
  if (e instanceof ApiError) return e
  if (isAxiosError(e)) {
    if (!e.response) {
      return new ApiError({
        status: 0,
        code: 'network_error',
        message: 'Could not reach the BriefReady API. Check that the backend is running and the API URL is correct.',
      })
    }
    let data: unknown = e.response.data
    if (data instanceof Blob) data = await readBlobJson(data)
    if (isEnvelope(data)) {
      return new ApiError({
        status: e.response.status,
        code: data.error.code,
        message: data.error.message,
        details: data.error.details,
        requestId: data.error.request_id,
      })
    }
    return new ApiError({ status: e.response.status, code: 'http_error', message: `Request failed with status ${e.response.status}.` })
  }
  return new ApiError({ status: -1, code: 'client_error', message: e instanceof Error ? e.message : 'Unexpected error.' })
}

/** Human-readable message for UI display, including field-level validation hints. */
export function describeError(err: ApiError): string {
  if (err.code === 'validation_error' && err.details.length > 0) {
    const first = err.details[0]
    const loc = Array.isArray(first?.loc) ? (first.loc as unknown[]).filter((p) => p !== 'body').join('.') : ''
    const msg = typeof first?.msg === 'string' ? first.msg : err.message
    return loc ? `${msg} (${loc})` : msg
  }
  return err.message
}
