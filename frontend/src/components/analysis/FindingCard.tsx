import { Quote } from 'lucide-react'
import type { ReactNode } from 'react'
import type { Evidence, Finding } from '../../api/types'
import { cn } from '../../lib/format'
import { severityLabel, typeLabel } from '../../lib/labels'
import { ReviewBadge, StatusBadge } from './StatusBadge'

export function EvidenceQuote({ ev, active, onSelect, label }: { ev: Evidence; active: boolean; onSelect?: (id: string) => void; label?: string }) {
  const body = (
    <>
      <Quote size={14} aria-hidden="true" className="mt-0.5 shrink-0 text-accent-ink" />
      <span className="min-w-0">
        {label ? <span className="mr-1 font-semibold">{label}</span> : null}
        <span className="italic">“{ev.quote}”</span>
        <span className="ml-1.5 font-mono text-[0.6875rem] text-muted not-italic">{ev.message_id}</span>
      </span>
    </>
  )
  const cls = cn(
    'flex w-full items-start gap-2 rounded-xl border-[1.5px] px-3 py-2 text-left text-sm',
    active ? 'border-accent bg-accent-soft' : 'border-hairline bg-ivory/60',
  )
  return onSelect ? (
    <button type="button" className={cn(cls, 'hover:border-line')} onClick={() => onSelect(ev.id)} aria-pressed={active} aria-label={`Show evidence ${ev.id} in message ${ev.message_id}: ${ev.quote}`}>
      {body}
    </button>
  ) : (
    <div className={cls}>{body}</div>
  )
}

export function FindingCard({ finding, evidenceById, activeEvidenceId, onSelectEvidence, actions, footer, evidenceUnavailable = false }: {
  finding: Finding
  evidenceById: Map<string, Evidence>
  activeEvidenceId: string | null
  onSelectEvidence?: (id: string) => void
  actions?: ReactNode
  footer?: ReactNode
  evidenceUnavailable?: boolean
}) {
  const f = finding
  const rejected = f.review_state === 'rejected'
  const quotes = (f.evidence_ids ?? []).map((id) => evidenceById.get(id)).filter((e): e is Evidence => Boolean(e))
  const sides = evidenceUnavailable ? [] : (f.conflict?.sides ?? [])

  return (
    <article
      aria-labelledby={`finding-${f.id}-title`}
      className={cn('card-flat flex flex-col gap-3 p-4 sm:p-5', rejected && 'opacity-60')}
      data-finding={f.id}
    >
      <header className="flex flex-wrap items-center gap-2">
        <StatusBadge status={f.status} />
        <span className="text-xs font-semibold text-muted">{typeLabel[f.type]}</span>
        {f.category ? <span className="text-xs text-muted">· {f.category}</span> : null}
        {f.polarity === 'exclude' ? <span className="rounded-full border-[1.5px] border-line px-2 py-0.5 text-[0.6875rem] font-semibold">Exclusion</span> : null}
        <span className="ml-auto flex items-center gap-2">
          {f.severity && f.status !== 'confirmed' ? <span className="text-[0.6875rem] font-semibold text-muted">{severityLabel[f.severity]} priority</span> : null}
          <ReviewBadge state={f.review_state ?? 'pending'} />
        </span>
      </header>

      <div>
        <h3 id={`finding-${f.id}-title`} className={cn('font-sans text-base font-semibold leading-snug tracking-normal', rejected && 'line-through')}>
          {f.title}
        </h3>
        {f.statement && f.statement !== f.title ? <p className="mt-1 text-sm leading-relaxed text-muted">{f.statement}</p> : null}
      </div>

      {sides.length > 0 ? (
        <div className="flex flex-col gap-2">
          <p className="eyebrow text-[0.6875rem] text-status-conflict">Conflicting statements</p>
          {sides.map((s, i) => {
            const ev = evidenceById.get(s.evidence_id)
            const chosen = f.resolution?.chosen_evidence_id === s.evidence_id
            return ev ? (
              <div key={s.evidence_id} className="flex flex-col gap-1">
                <EvidenceQuote ev={ev} active={ev.id === activeEvidenceId} onSelect={onSelectEvidence} label={`Side ${String.fromCharCode(65 + i)}${s.value ? ` (${s.value})` : ''}:`} />
                {chosen ? <span className="ml-1 text-xs font-semibold text-status-confirmed">✓ Chosen resolution</span> : null}
              </div>
            ) : null
          })}
          {f.resolution?.resolution_text ? (
            <p className="rounded-xl border-[1.5px] border-status-confirmed bg-status-confirmed-soft px-3 py-2 text-sm">
              <span className="font-semibold">Resolved as:</span> {f.resolution.resolution_text}
            </p>
          ) : null}
        </div>
      ) : quotes.length > 0 ? (
        <div className="flex flex-col gap-2">
          {quotes.map((ev) => (
            <EvidenceQuote key={ev.id} ev={ev} active={ev.id === activeEvidenceId} onSelect={onSelectEvidence} />
          ))}
        </div>
      ) : (
        <p className="rounded-xl border-[1.5px] border-dashed border-hairline px-3 py-2 text-sm text-muted">
          {evidenceUnavailable && (f.evidence_ids?.length ?? 0) > 0
            ? `Backed by ${f.evidence_ids?.length} quote(s). Quotes for confirmed items are listed in the brief.`
            : f.status === 'missing'
            ? 'No quote: the client never stated this, which is exactly why it is flagged.'
            : f.source === 'user'
              ? 'Added by a reviewer, with no quote attached.'
              : 'No supporting quote.'}
        </p>
      )}

      {f.rationale && f.source !== 'user' ? <p className="text-xs leading-relaxed text-muted">{f.rationale}</p> : null}
      {f.reviewer_note ? (
        <p className="text-xs leading-relaxed">
          <span className="font-semibold">Reviewer note:</span> {f.reviewer_note}
        </p>
      ) : null}
      {actions ? <div className="flex flex-wrap gap-2 border-t-[1.5px] border-hairline pt-3">{actions}</div> : null}
      {footer}
    </article>
  )
}
