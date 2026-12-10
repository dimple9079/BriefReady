import { AxiosError, AxiosHeaders } from 'axios'
import { describe, expect, it } from 'vitest'
import { ApiError, describeError, toApiError } from '../api/errors'

function axiosErr(status: number, data: unknown): AxiosError {
  const headers = new AxiosHeaders()
  return new AxiosError('fail', 'ERR', { headers }, null, { status, statusText: '', data, headers, config: { headers } })
}

describe('toApiError', () => {
  it('parses the backend error envelope', async () => {
    const e = await toApiError(axiosErr(404, { error: { code: 'no_analysis', message: 'Not analysed yet.', details: null, request_id: 'r1' } }))
    expect(e).toBeInstanceOf(ApiError)
    expect(e.status).toBe(404)
    expect(e.code).toBe('no_analysis')
    expect(e.message).toBe('Not analysed yet.')
    expect(e.requestId).toBe('r1')
  })

  it('parses an envelope delivered as a Blob (file downloads)', async () => {
    const blob = new Blob([JSON.stringify({ error: { code: 'not_found', message: 'Gone', details: null, request_id: null } })], { type: 'application/json' })
    const e = await toApiError(axiosErr(404, blob))
    expect(e.code).toBe('not_found')
  })

  it('reports network failures without a response', async () => {
    const e = await toApiError(new AxiosError('Network Error', 'ERR_NETWORK'))
    expect(e.isNetwork).toBe(true)
    expect(e.code).toBe('network_error')
  })

  it('falls back for non-envelope bodies', async () => {
    const e = await toApiError(axiosErr(502, '<html>bad gateway</html>'))
    expect(e.code).toBe('http_error')
    expect(e.status).toBe(502)
  })

  it('describes validation errors with the field location', () => {
    const e = new ApiError({ status: 422, code: 'validation_error', message: 'Invalid', details: [{ loc: ['body', 'name'], msg: 'Field required' }] })
    expect(describeError(e)).toBe('Field required (name)')
  })
})
