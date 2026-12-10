/**
 * Contract guard: every (method, path) the frontend calls in src/api/endpoints.ts must exist in the
 * Phase 1 OpenAPI document (docs/openapi.json). Fails if the frontend invents a route.
 */
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'

const root = resolve(__dirname, '../../..')
const spec = JSON.parse(readFileSync(resolve(root, 'docs/openapi.json'), 'utf8')) as { paths: Record<string, Record<string, unknown>> }
const source = readFileSync(resolve(__dirname, '../api/endpoints.ts'), 'utf8')

const norm = (p: string) => p.replace(/\{[^}]+\}/g, '{}')
const specRoutes = new Set(Object.entries(spec.paths).flatMap(([p, ops]) => Object.keys(ops).map((m) => `${m.toUpperCase()} ${norm(p)}`)))

function extractCalls(): string[] {
  const calls: string[] = []
  const re = /\b(get|post|patch|put|del)(?:<[^>]*>)?\(\s*(P\(id\)|`[^`]+`|'[^']+')|download\(\s*'(get|post)',\s*(`[^`]+`|'[^']+')/g
  for (const m of source.matchAll(re)) {
    const method = (m[1] ?? m[3] ?? '').replace('del', 'delete').toUpperCase()
    let path = (m[2] ?? m[4] ?? '').replace(/^[`']|[`']$/g, '')
    path = path.replace(/^P\(id\)$/, '/api/v1/projects/{}').replace(/\$\{P\(id\)\}/g, '/api/v1/projects/{}').replace(/\$\{[^}]+\}/g, '{}')
    calls.push(`${method} ${path}`)
  }
  return calls
}

describe('API contract', () => {
  const calls = extractCalls()

  it('finds the endpoint calls', () => {
    expect(calls.length).toBeGreaterThan(40)
  })

  it.each(calls)('%s exists in docs/openapi.json', (call) => {
    expect(specRoutes.has(call)).toBe(true)
  })
})
