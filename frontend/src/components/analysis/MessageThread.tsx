import { useEffect, useMemo, useRef, type ReactNode } from 'react'
import type { Evidence, Message } from '../../api/types'
import { cn } from '../../lib/format'

/** Split message text into plain and evidence-highlighted segments using backend offsets. */
export function segments(text: string, ev: Evidence[]): { text: string; ev?: Evidence }[] {
  const sorted = [...ev].filter((e) => e.start >= 0 && e.end <= text.length && e.end > e.start).sort((a, b) => a.start - b.start)
  const out: { text: string; ev?: Evidence }[] = []
  let pos = 0
  for (const e of sorted) {
    if (e.start < pos) continue // overlapping span: keep the first one, the quote is still shown on its finding
    if (e.start > pos) out.push({ text: text.slice(pos, e.start) })
    out.push({ text: text.slice(e.start, e.end), ev: e })
    pos = e.end
  }
  if (pos < text.length) out.push({ text: text.slice(pos) })
  return out
}

export function MessageThread({ messages, evidence, activeEvidenceId, onSelectEvidence, emptyHint }: {
  messages: Message[]
  evidence: Evidence[]
  activeEvidenceId: string | null
  onSelectEvidence?: (evidenceId: string) => void
  emptyHint?: ReactNode
}) {
  const byMessage = useMemo(() => {
    const m = new Map<string, Evidence[]>()
    for (const e of evidence) m.set(e.message_id, [...(m.get(e.message_id) ?? []), e])
    return m
  }, [evidence])
  const containerRef = useRef<HTMLOListElement>(null)

  useEffect(() => {
    if (!activeEvidenceId) return
    const el = containerRef.current?.querySelector<HTMLElement>(`[data-evidence="${CSS.escape(activeEvidenceId)}"]`)
    el?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  }, [activeEvidenceId])

  if (messages.length === 0) return <>{emptyHint}</>

  return (
    <ol ref={containerRef} className="flex flex-col gap-3" aria-label="Client conversation">
      {messages.map((m) => (
        <li key={m.id} id={`msg-${m.id}`} className="rounded-2xl border-[1.5px] border-line bg-surface px-4 py-3">
          <div className="mb-1.5 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs text-muted">
            <span className="rounded-md bg-ink px-1.5 py-0.5 font-mono text-[0.6875rem] font-semibold text-on-dark">{m.id}</span>
            {m.sender ? <span className="font-semibold text-ink">{m.sender}</span> : null}
            {m.timestamp ? <span>{m.timestamp}</span> : null}
          </div>
          <p className="text-[0.9375rem] leading-relaxed whitespace-pre-wrap break-words">
            {segments(m.text, byMessage.get(m.id) ?? []).map((s, i) =>
              s.ev ? (
                <mark
                  key={i}
                  data-evidence={s.ev.id}
                  data-active={s.ev.id === activeEvidenceId}
                  className={cn('evidence-mark', onSelectEvidence && 'cursor-pointer')}
                  onClick={onSelectEvidence ? () => onSelectEvidence(s.ev!.id) : undefined}
                  title={`Evidence ${s.ev.id}`}
                >
                  {s.text}
                </mark>
              ) : (
                <span key={i}>{s.text}</span>
              ),
            )}
          </p>
        </li>
      ))}
    </ol>
  )
}
