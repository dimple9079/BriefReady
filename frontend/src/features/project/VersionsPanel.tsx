import { GitCompare, Plus } from 'lucide-react'
import { useState } from 'react'
import { projectsApi } from '../../api/endpoints'
import type { FindingChange, VersionCompare } from '../../api/types'
import { Button } from '../../components/ui/Button'
import { Card, SectionHeading } from '../../components/ui/Card'
import { EmptyState, SkeletonCard } from '../../components/ui/EmptyState'
import { SelectField, TextField } from '../../components/ui/Field'
import { ErrorNotice } from '../../components/ui/Notice'
import { formatDate, formatPercent } from '../../lib/format'
import { typeLabel } from '../../lib/labels'
import { useAction, useAsync } from '../../lib/useAsync'

function Changes({ title, items }: { title: string; items: FindingChange[] }) {
  return (
    <div>
      <h4 className="eyebrow mb-2 text-muted">{title} · {items.length}</h4>
      {items.length === 0 ? (
        <p className="text-sm text-muted">None</p>
      ) : (
        <ul className="flex flex-col gap-1.5">
          {items.map((c) => (
            <li key={c.key} className="rounded-xl border-[1.5px] border-hairline bg-surface px-3 py-2 text-sm">
              <span className="font-semibold">{c.title}</span> <span className="text-muted">· {typeLabel[c.type]}</span>
              {c.changes && Object.keys(c.changes).length > 0 ? (
                <ul className="mt-1 text-xs text-muted">
                  {Object.entries(c.changes).map(([k, v]) => (
                    <li key={k}>
                      {k}: {JSON.stringify(v)}
                    </li>
                  ))}
                </ul>
              ) : null}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

export function VersionsPanel({ projectId, canEdit }: { projectId: string; canEdit: boolean }) {
  const versions = useAsync(() => projectsApi.versions(projectId), [projectId])
  const [label, setLabel] = useState('')
  const [from, setFrom] = useState<number | null>(null)
  const [to, setTo] = useState<number | null>(null)
  const [diff, setDiff] = useState<VersionCompare | null>(null)

  const create = useAction(async () => {
    await projectsApi.createVersion(projectId, label.trim() || null)
    setLabel('')
    await versions.reload()
  }, { exclusive: true })
  const compare = useAction(async (a: number, b: number) => setDiff(await projectsApi.compareVersions(projectId, a, b)))

  const list = versions.data ?? []
  const fromV = from ?? list.at(-2)?.number ?? list[0]?.number ?? null
  const toV = to ?? list.at(-1)?.number ?? null

  return (
    <div className="grid gap-10 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
      <section className="flex flex-col gap-4">
        <SectionHeading eyebrow="History" title="Versions" description="A snapshot is saved on every analysis. Save one manually before big review changes." />
        {canEdit ? (
          <form
            className="flex items-end gap-2"
            onSubmit={(e) => {
              e.preventDefault()
              void create.run()
            }}
          >
            <TextField wrapClassName="flex-1" label="Snapshot label (optional)" value={label} onChange={(e) => setLabel(e.target.value)} placeholder="After client call" />
            <Button type="submit" variant="secondary" loading={create.pending} icon={<Plus size={16} aria-hidden="true" />}>
              Save version
            </Button>
          </form>
        ) : null}
        {create.error ? <ErrorNotice error={create.error} title="Could not save a version" /> : null}
        {versions.loading && !versions.data ? (
          <SkeletonCard />
        ) : versions.error ? (
          <ErrorNotice error={versions.error} onRetry={() => void versions.reload()} />
        ) : list.length === 0 ? (
          <EmptyState title="No versions yet">Analyse the conversation to create the first version.</EmptyState>
        ) : (
          <ol className="flex flex-col gap-2">
            {[...list].reverse().map((v) => (
              <li key={v.id} className="card-flat flex items-center gap-4 px-4 py-3">
                <span className="font-display text-2xl font-bold tabular-nums">v{v.number}</span>
                <div className="min-w-0 flex-1">
                  <p className="truncate font-semibold">{v.label}</p>
                  <p className="text-xs text-muted">{formatDate(v.created_at)} · {v.finding_count} findings</p>
                </div>
                <span className="text-sm font-semibold tabular-nums">{formatPercent(v.resolution_percent)}</span>
              </li>
            ))}
          </ol>
        )}
      </section>
      <section className="flex flex-col gap-4">
        <SectionHeading eyebrow="What changed" title="Compare versions" />
        {list.length < 2 ? (
          <EmptyState icon={<GitCompare size={28} aria-hidden="true" />} title="Need two versions">Re-analyse or save a version to compare changes over time.</EmptyState>
        ) : (
          <Card flat className="flex flex-col gap-5 p-5">
            <div className="flex flex-wrap items-end gap-3">
              <SelectField label="From" value={fromV ?? ''} onChange={(e) => setFrom(Number(e.target.value))}>
                {list.map((v) => <option key={v.id} value={v.number}>v{v.number} · {v.label}</option>)}
              </SelectField>
              <SelectField label="To" value={toV ?? ''} onChange={(e) => setTo(Number(e.target.value))}>
                {list.map((v) => <option key={v.id} value={v.number}>v{v.number} · {v.label}</option>)}
              </SelectField>
              <Button onClick={() => fromV !== null && toV !== null && void compare.run(fromV, toV)} loading={compare.pending} disabled={fromV === null || toV === null || fromV === toV}>
                Compare
              </Button>
            </div>
            {compare.error ? <ErrorNotice error={compare.error} title="Compare failed" /> : null}
            {diff ? (
              <div className="flex flex-col gap-5">
                <p className="text-sm">
                  v{diff.from_version} → v{diff.to_version}: coverage {formatPercent(diff.coverage_from)} → <span className="font-semibold">{formatPercent(diff.coverage_to)}</span> ({diff.coverage_delta >= 0 ? '+' : ''}
                  {diff.coverage_delta.toFixed(1)} pts) · {diff.messages_added} message(s) added, {diff.messages_removed} removed · {diff.unchanged} unchanged
                </p>
                <Changes title="Added" items={diff.added} />
                <Changes title="Changed" items={diff.changed} />
                <Changes title="Removed" items={diff.removed} />
              </div>
            ) : null}
          </Card>
        )}
      </section>
    </div>
  )
}
