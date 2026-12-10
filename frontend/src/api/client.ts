import axios, { type AxiosRequestConfig } from 'axios'
import { config } from '../config/env'
import { tokenStore } from '../auth/tokenStore'
import { toApiError } from './errors'

export const http = axios.create({
  baseURL: config.apiBaseUrl,
  timeout: 60_000,
  headers: { Accept: 'application/json' },
})

http.interceptors.request.use((req) => {
  const token = tokenStore.get()?.access_token
  if (token) req.headers.set('Authorization', `Bearer ${token}`)
  return req
})

http.interceptors.response.use(undefined, async (e: unknown) => {
  const err = await toApiError(e)
  // An expired or revoked token: drop the session so the UI returns to the signed-out state.
  if (err.status === 401 && tokenStore.get()) tokenStore.clear()
  throw err
})

export async function get<T>(url: string, cfg?: AxiosRequestConfig): Promise<T> {
  return (await http.get<T>(url, cfg)).data
}
export async function post<T>(url: string, body?: unknown, cfg?: AxiosRequestConfig): Promise<T> {
  return (await http.post<T>(url, body, cfg)).data
}
export async function patch<T>(url: string, body?: unknown): Promise<T> {
  return (await http.patch<T>(url, body)).data
}
export async function put<T>(url: string, body?: unknown): Promise<T> {
  return (await http.put<T>(url, body)).data
}
export async function del(url: string): Promise<void> {
  await http.delete(url)
}

export interface DownloadedFile {
  blob: Blob
  filename: string
}

function filenameFrom(disposition: unknown, fallback: string): string {
  if (typeof disposition !== 'string') return fallback
  const m = /filename="?([^";]+)"?/i.exec(disposition)
  return m?.[1] ?? fallback
}

/** Fetch a file attachment (Markdown or PDF export) produced by the backend. */
export async function download(method: 'get' | 'post', url: string, fallbackName: string, body?: unknown, params?: Record<string, string>): Promise<DownloadedFile> {
  const res = await http.request<Blob>({ method, url, data: body, params, responseType: 'blob' })
  return { blob: res.data, filename: filenameFrom(res.headers['content-disposition'], fallbackName) }
}

/** Hand a downloaded file to the browser. */
export function saveFile(file: DownloadedFile): void {
  const href = URL.createObjectURL(file.blob)
  const a = document.createElement('a')
  a.href = href
  a.download = file.filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(href), 1000)
}
