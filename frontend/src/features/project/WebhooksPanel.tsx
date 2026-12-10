import { Plus, Send, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { projectsApi } from '../../api/endpoints'
import type { WebhookEvent, WebhookOut } from '../../api/types'
import { Button } from '../../components/ui/Button'
import { Card, SectionHeading } from '../../components/ui/Card'
import { EmptyState, SkeletonCard } from '../../components/ui/EmptyState'
import { TextField } from '../../components/ui/Field'
import { ErrorNotice, Notice } from '../../components/ui/Notice'
import { formatDate } from '../../lib/format'
import { WEBHOOK_EVENTS } from '../../lib/labels'
import { useAction, useAsync } from '../../lib/useAsync'

function Deliveries({ projectId, hook }: { projectId: string; hook: WebhookOut }) {
  const d = useAsync(() => projectsApi.deliveries(projectId, hook.id), [projectId, hook.id])
  if (d.loading && !d.data) return <p className="text-xs text-muted">Loading deliveries…</p>
  if (d.error) return <ErrorNotice error={d.error} onRetry={() => void d.reload()} />
  const items = d.data ?? []
  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center justify-between">
        <h4 className="eyebrow text-muted">Delivery log</h4>
        <button type="button" className="text-xs font-semibold underline" onClick={() => void d.reload()}>Refresh</button>
      </div>
      {items.length === 0 ? (
        <p className="text-xs text-muted">No deliveries yet.</p>
      ) : (
        <ul className="flex flex-col gap-1 text-xs">
          {items.map((x) => (
            <li key={x.id} className="flex flex-wrap gap-x-3 rounded-lg bg-ivory px-2 py-1.5">
              <span className={`font-semibold ${x.success ? 'text-status-confirmed' : 'text-danger'}`}>{x.success ? '✓ Delivered' : '✕ Failed'}</span>
              <span className="font-mono">{x.event}</span>
              <span>{x.status_code ?? '—'}</span>
              <span>{x.attempts} attempt{x.attempts === 1 ? '' : 's'}</span>
              <span className="text-muted">{formatDate(x.created_at)}</span>
              {x.error ? <span className="w-full text-danger">{x.error}</span> : null}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

export function WebhooksPanel({ projectId }: { projectId: string }) {
  const hooks = useAsync(() => projectsApi.webhooks(projectId), [projectId])
  const [url, setUrl] = useState('')
  const [description, setDescription] = useState('')
  const [events, setEvents] = useState<WebhookEvent[]>(['analysis.completed', 'brief.generated'])
  const [secret, setSecret] = useState<{ id: string; secret: string } | null>(null)
  const [tested, setTested] = useState<string | null>(null)

  const act = useAction(async (fn: () => Promise<unknown>) => {
    await fn()
    await hooks.reload()
  })

  return (
    <div className="grid gap-10 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
      <section className="flex flex-col gap-4">
        <SectionHeading eyebrow="Integrations" title="Webhooks" description="BriefReady POSTs signed JSON (HMAC-SHA256) to your URL when these events happen. Failed deliveries are retried." />
        <Card flat className="p-5">
          <form
            className="flex flex-col gap-4"
            onSubmit={(e) => {
              e.preventDefault()
              void act.run(async () => {
                const h = await projectsApi.createWebhook(projectId, { url: url.trim(), events, description: description.trim() || null, active: true })
                if (h.secret) setSecret({ id: h.id, secret: h.secret })
                setUrl('')
                setDescription('')
              })
            }}
          >
            <TextField label="Endpoint URL" type="url" required value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://example.com/hooks/briefready" hint="Must be a public HTTPS URL." />
            <TextField label="Description (optional)" value={description} onChange={(e) => setDescription(e.target.value)} />
            <fieldset>
              <legend className="mb-2 text-sm font-semibold">Events</legend>
              <div className="grid gap-2 sm:grid-cols-2">
                {WEBHOOK_EVENTS.filter((ev) => ev !== 'webhook.test').map((ev) => (
                  <label key={ev} className="flex items-center gap-2 font-mono text-xs">
                    <input type="checkbox" className="size-4 accent-[var(--color-accent)]" checked={events.includes(ev)} onChange={(e) => setEvents((cur) => (e.target.checked ? [...cur, ev] : cur.filter((x) => x !== ev)))} />
                    {ev}
                  </label>
                ))}
              </div>
            </fieldset>
            <Button type="submit" className="self-start" loading={act.pending} disabled={!url.trim() || events.length === 0} icon={<Plus size={16} aria-hidden="true" />}>
              Add webhook
            </Button>
          </form>
        </Card>
        {act.error ? <ErrorNotice error={act.error} title="Webhook update failed" /> : null}
        {secret ? (
          <Notice tone="success" title="Signing secret. Copy it now; it won’t be shown again.">
            <code className="mt-1 block font-mono text-xs break-all">{secret.secret}</code>
          </Notice>
        ) : null}
      </section>
      <section className="flex flex-col gap-4">
        {hooks.loading && !hooks.data ? (
          <SkeletonCard />
        ) : hooks.error ? (
          <ErrorNotice error={hooks.error} onRetry={() => void hooks.reload()} />
        ) : (hooks.data ?? []).length === 0 ? (
          <EmptyState title="No webhooks yet">Add an endpoint to get notified when analyses finish or briefs are generated.</EmptyState>
        ) : (
          <ul className="flex flex-col gap-4">
            {(hooks.data ?? []).map((h) => (
              <li key={h.id} className="card-flat flex flex-col gap-3 p-4">
                <div className="flex flex-wrap items-start gap-3">
                  <div className="min-w-0 flex-1">
                    <p className="font-mono text-sm break-all">{h.url}</p>
                    <p className="text-xs text-muted">
                      {h.description ? `${h.description} · ` : ''}secret {h.secret_hint} · {h.events.join(', ')}
                    </p>
                  </div>
                  <label className="flex items-center gap-2 text-sm font-semibold">
                    <input type="checkbox" className="size-4 accent-[var(--color-accent)]" checked={h.active} onChange={(e) => void act.run(() => projectsApi.updateWebhook(projectId, h.id, { active: e.target.checked }))} />
                    Active
                  </label>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button size="sm" variant="secondary" icon={<Send size={15} aria-hidden="true" />} onClick={() => void act.run(async () => { await projectsApi.testWebhook(projectId, h.id); setTested(h.id) })}>
                    Send test event
                  </Button>
                  <Button size="sm" variant="danger" icon={<Trash2 size={15} aria-hidden="true" />} onClick={() => void act.run(() => projectsApi.removeWebhook(projectId, h.id))}>
                    Delete
                  </Button>
                  {tested === h.id ? <span className="self-center text-xs text-muted">Test queued. Refresh the log in a moment.</span> : null}
                </div>
                <Deliveries projectId={projectId} hook={h} />
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}
