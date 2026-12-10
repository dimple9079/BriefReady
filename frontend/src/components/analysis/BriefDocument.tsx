import { CircleCheck, Quote, ShieldCheck, TriangleAlert } from 'lucide-react'
import type { ReactNode } from 'react'
import type { Brief, BriefItem, ExcludedItem } from '../../api/types'
import { formatDate } from '../../lib/format'
import { modeLabel, projectTypeLabel, statusLabel, toneLabel, typeLabel } from '../../lib/labels'
import { QuestionsList } from './QuestionsList'

function Block({ title, count, children, note }: { title: string; count?: number; children: ReactNode; note?: string }) {
  return (
    <section className="border-t-[1.5px] border-line pt-5">
      <h3 className="mb-1 flex items-baseline gap-2 text-lg font-bold">
        {title}
        {count !== undefined ? <span className="font-sans text-sm font-semibold text-muted tabular-nums">{count}</span> : null}
      </h3>
      {note ? <p className="mb-3 text-sm text-muted">{note}</p> : <div className="mb-3" />}
      {children}
    </section>
  )
}

function Items({ items, empty }: { items: BriefItem[]; empty: string }) {
  if (items.length === 0) return <p className="text-sm text-muted">{empty}</p>
  return (
    <ul className="flex flex-col gap-3">
      {items.map((it) => (
        <li key={it.finding_id} className="flex gap-3">
          <CircleCheck size={18} aria-hidden="true" className="mt-0.5 shrink-0 text-status-confirmed" />
          <div className="min-w-0">
            <p className="font-semibold leading-snug">{it.title}</p>
            {it.statement && it.statement !== it.title ? <p className="text-sm text-muted">{it.statement}</p> : null}
            {(it.evidence ?? []).map((e) => (
              <p key={e.evidence_id} className="mt-1 flex gap-1.5 text-sm italic text-muted">
                <Quote size={13} aria-hidden="true" className="mt-1 shrink-0" />“{e.quote}” <span className="font-mono text-xs not-italic">{e.message_id}</span>
              </p>
            ))}
            <p className="mt-1 text-xs text-muted">Confirmed by {it.confirmed_by === 'reviewer' ? 'your review' : 'the client'}</p>
          </div>
        </li>
      ))}
    </ul>
  )
}

function Excluded({ items, empty }: { items: ExcludedItem[]; empty: string }) {
  if (items.length === 0) return <p className="text-sm text-muted">{empty}</p>
  return (
    <ul className="flex flex-col gap-2">
      {items.map((it) => (
        <li key={it.finding_id} className="rounded-xl border-[1.5px] border-hairline bg-ivory/60 px-3 py-2 text-sm">
          <span className="font-semibold">{it.title}</span>
          <span className="text-muted"> · {typeLabel[it.type]} · {statusLabel[it.status]}</span>
          <p className="text-xs text-muted">{it.reason}</p>
        </li>
      ))}
    </ul>
  )
}

/** Renders the backend's confirmed-only brief. Nothing here is computed client-side. */
export function BriefDocument({ brief }: { brief: Brief }) {
  const cr = brief.confirmed_requirements
  const gate = brief.gate
  const groups: { key: keyof typeof cr; title: string }[] = [
    { key: 'deliverables', title: 'Deliverables' },
    { key: 'features', title: 'Features' },
    { key: 'constraints', title: 'Constraints' },
    { key: 'dates', title: 'Dates' },
    { key: 'responsibilities', title: 'Responsibilities' },
  ]
  const confirmedCount = groups.reduce((n, g) => n + (cr[g.key]?.length ?? 0), 0)
  return (
    <article className="card flex flex-col gap-6 p-6 sm:p-8" aria-label="Confirmed brief">
      <header className="flex flex-col gap-3">
        <p className="eyebrow text-accent-ink">Confirmed-only brief</p>
        <h2 className="text-3xl font-bold leading-tight">{brief.project_name ?? 'Untitled project'}</h2>
        <p className="text-sm text-muted">
          {projectTypeLabel[brief.project_type]} · {modeLabel[brief.analysis_mode]} · {toneLabel[brief.tone]} · generated {formatDate(brief.generated_at)}
        </p>
        <p className="leading-relaxed">{brief.overview}</p>
        <div
          className={`flex items-start gap-3 rounded-2xl border-[1.5px] px-4 py-3 text-sm ${gate.ready_to_send ? 'border-status-confirmed bg-status-confirmed-soft' : 'border-status-unclear bg-status-unclear-soft'}`}
        >
          {gate.ready_to_send ? (
            <ShieldCheck size={20} aria-hidden="true" className="shrink-0 text-status-confirmed" />
          ) : (
            <TriangleAlert size={20} aria-hidden="true" className="shrink-0 text-status-unclear" />
          )}
          <div>
            <p className="font-semibold">{gate.ready_to_send ? 'Ready to send' : 'Not ready to send yet'}</p>
            <p>
              Final check: {gate.included} item{gate.included === 1 ? '' : 's'} included, {gate.excluded} held back
              {gate.integrity_failures > 0 ? `, ${gate.integrity_failures} failed integrity checks` : ''}.
            </p>
            {gate.blockers && gate.blockers.length > 0 ? (
              <ul className="mt-1 list-disc pl-5">
                {gate.blockers.map((b) => (
                  <li key={b}>{b}</li>
                ))}
              </ul>
            ) : null}
          </div>
        </div>
      </header>

      <Block title="Confirmed requirements" count={confirmedCount} note="Only items the client stated explicitly, or that you confirmed in review.">
        <div className="flex flex-col gap-5">
          {groups.map((g) =>
            (cr[g.key]?.length ?? 0) > 0 ? (
              <div key={g.key}>
                <h4 className="eyebrow mb-2 text-muted">{g.title}</h4>
                <Items items={cr[g.key] ?? []} empty="" />
              </div>
            ) : null,
          )}
          {confirmedCount === 0 ? <p className="text-sm text-muted">Nothing is confirmed yet.</p> : null}
        </div>
      </Block>

      <Block title="Deliverables checklist" count={brief.deliverables_checklist.length}>
        {brief.deliverables_checklist.length === 0 ? (
          <p className="text-sm text-muted">No confirmed deliverables yet.</p>
        ) : (
          <ul className="flex flex-col gap-1.5">
            {brief.deliverables_checklist.map((c) => (
              <li key={c.id} className="flex items-center gap-2 text-sm">
                <span aria-hidden="true" className={`grid size-5 place-items-center rounded border-[1.5px] border-line ${c.done ? 'bg-ink text-on-dark' : 'bg-surface'}`}>
                  {c.done ? '✓' : ''}
                </span>
                <span className={c.done ? 'line-through text-muted' : ''}>{c.label}</span>
                <span className="sr-only">{c.done ? '(done)' : '(not done)'}</span>
              </li>
            ))}
          </ul>
        )}
      </Block>

      <Block title="Unresolved decisions" count={brief.unresolved_decisions.length} note="Must be settled with the client before work starts.">
        <Excluded items={brief.unresolved_decisions} empty="No unresolved decisions." />
      </Block>

      <Block title="Not stated" count={brief.not_stated.length} note="Expected for this kind of project, but never mentioned.">
        {brief.not_stated.length === 0 ? (
          <p className="text-sm text-muted">Nothing expected is missing.</p>
        ) : (
          <ul className="flex flex-wrap gap-2">
            {brief.not_stated.map((n) => (
              <li key={n} className="rounded-full border-[1.5px] border-dashed border-status-missing px-3 py-1 text-sm">
                {n}
              </li>
            ))}
          </ul>
        )}
      </Block>

      <Block title="Out of scope" count={brief.exclusions.length} note="Things the client explicitly ruled out.">
        <Items items={brief.exclusions} empty="No explicit exclusions." />
      </Block>

      <Block title="Held back from the brief" count={brief.unconfirmed.length} note="Rejected, unclear or unverified items. They stay out until confirmed.">
        <Excluded items={brief.unconfirmed} empty="Nothing held back." />
      </Block>

      <Block title="Questions for the client" count={brief.client_questions.length}>
        <QuestionsList questions={brief.client_questions} />
      </Block>
    </article>
  )
}
