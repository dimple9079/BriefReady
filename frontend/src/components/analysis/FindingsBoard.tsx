import { Search } from 'lucide-react'
import { useMemo, useState, type ReactNode } from 'react'
import type { Evidence, Finding, FindingStatus } from '../../api/types'
import { STATUS_ORDER, statusLabel } from '../../lib/labels'
import { EmptyState } from '../ui/EmptyState'
import { Segmented } from '../ui/Segmented'
import { FindingCard } from './FindingCard'

type Filter = 'all' | FindingStatus

/** Filterable list of findings. Filtering is presentational only; the backend owns the data. */
export function FindingsBoard({ findings, evidence, activeEvidenceId, onSelectEvidence, renderActions, toolbar, evidenceUnavailable = false }: {
  findings: Finding[]
  evidence: Evidence[]
  activeEvidenceId: string | null
  onSelectEvidence?: (id: string) => void
  renderActions?: (f: Finding) => ReactNode
  toolbar?: ReactNode
  evidenceUnavailable?: boolean
}) {
  const [filter, setFilter] = useState<Filter>('all')
  const [query, setQuery] = useState('')
  const evidenceById = useMemo(() => new Map(evidence.map((e) => [e.id, e])), [evidence])
  const counts = useMemo(() => {
    const c: Record<FindingStatus, number> = { confirmed: 0, unclear: 0, missing: 0, conflict: 0 }
    for (const f of findings) c[f.status] += 1
    return c
  }, [findings])
  const shown = useMemo(() => {
    const q = query.trim().toLowerCase()
    return findings.filter(
      (f) => (filter === 'all' || f.status === filter) && (!q || `${f.title} ${f.statement ?? ''} ${f.category ?? ''}`.toLowerCase().includes(q)),
    )
  }, [findings, filter, query])

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-3">
        <Segmented<Filter>
          label="Filter findings by status"
          size="sm"
          value={filter}
          onChange={setFilter}
          options={[{ value: 'all', label: 'All', count: findings.length }, ...STATUS_ORDER.map((s) => ({ value: s, label: statusLabel[s], count: counts[s] }))]}
        />
        <label className="relative min-w-48 flex-1">
          <span className="sr-only">Search findings</span>
          <Search size={16} aria-hidden="true" className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-muted" />
          <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search findings" className="field min-h-10 rounded-full py-1.5 pl-9 text-sm" />
        </label>
        {toolbar}
      </div>
      {shown.length === 0 ? (
        <EmptyState title={findings.length === 0 ? 'No findings yet' : 'Nothing matches this filter'}>
          {findings.length === 0 ? 'Run an analysis to see what the client confirmed, left unclear, never stated, or contradicted.' : 'Try another status or clear the search.'}
        </EmptyState>
      ) : (
        <ul className="flex flex-col gap-3" aria-label={`${shown.length} findings`}>
          {shown.map((f) => (
            <li key={f.id}>
              <FindingCard finding={f} evidenceById={evidenceById} activeEvidenceId={activeEvidenceId} onSelectEvidence={onSelectEvidence} actions={renderActions?.(f)} evidenceUnavailable={evidenceUnavailable} />
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
