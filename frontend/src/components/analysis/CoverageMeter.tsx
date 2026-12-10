import { useEffect, useRef } from 'react'
import gsap from 'gsap'
import type { Coverage, FindingStatus } from '../../api/types'
import { STATUS_ORDER, statusLabel } from '../../lib/labels'
import { StatusIcon } from './StatusBadge'

const barColor: Record<FindingStatus, string> = {
  confirmed: 'bg-status-confirmed',
  unclear: 'bg-status-unclear',
  missing: 'bg-status-missing',
  conflict: 'bg-status-conflict',
}

/** Resolution Coverage Meter. Every number comes from the backend `coverage` object. */
export function CoverageMeter({ coverage, dark = false }: { coverage: Coverage; dark?: boolean }) {
  const numRef = useRef<HTMLSpanElement>(null)
  const barRef = useRef<HTMLDivElement>(null)
  const pct = coverage.resolution_percent
  const prev = useRef(0)

  useEffect(() => {
    const el = numRef.current
    const bar = barRef.current
    if (!el || !bar) return
    const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
    const obj = { v: prev.current }
    prev.current = pct
    if (reduce) {
      el.textContent = `${Math.round(pct)}`
      bar.style.width = `${pct}%`
      return
    }
    const t = gsap.to(obj, { v: pct, duration: 0.8, ease: 'power2.out', onUpdate: () => { el.textContent = `${Math.round(obj.v)}` } })
    const b = gsap.to(bar, { width: `${pct}%`, duration: 0.8, ease: 'power2.out' })
    return () => { t.kill(); b.kill() }
  }, [pct])

  const by = coverage.by_status as Partial<Record<FindingStatus, number>>
  const sub = dark ? 'text-on-dark-muted' : 'text-muted'
  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-end justify-between gap-4">
        <div>
          <p className={`eyebrow ${sub}`}>Resolution coverage</p>
          <p className="font-display text-5xl font-bold leading-none tabular-nums" aria-live="polite">
            <span ref={numRef}>{Math.round(pct)}</span>
            <span className="text-2xl">%</span>
          </p>
        </div>
        <p className={`text-right text-sm ${sub}`}>
          <span className="font-semibold tabular-nums">{coverage.resolved}</span> of <span className="tabular-nums">{coverage.needs_resolution}</span> open items resolved
          <br />
          <span className="tabular-nums">{coverage.open_questions}</span> client question{coverage.open_questions === 1 ? '' : 's'} open
        </p>
      </div>
      <div
        className={`h-3 overflow-hidden rounded-full border-[1.5px] ${dark ? 'border-on-dark-muted bg-ink' : 'border-line bg-ivory'}`}
        role="progressbar"
        aria-label="Resolution coverage"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(pct)}
      >
        <div ref={barRef} className="h-full rounded-full bg-accent" style={{ width: `${pct}%` }} />
      </div>
      <ul className="flex flex-wrap gap-x-4 gap-y-2">
        {STATUS_ORDER.map((s) => (
          <li key={s} className={`flex items-center gap-1.5 text-sm whitespace-nowrap ${dark ? 'text-on-dark' : 'text-ink'}`}>
            <span className={`grid size-6 shrink-0 place-items-center rounded-full text-on-dark ${barColor[s]}`}>
              <StatusIcon status={s} size={13} />
            </span>
            <span className="font-semibold tabular-nums">{by[s] ?? 0}</span>
            <span className={sub}>{statusLabel[s]}</span>
          </li>
        ))}
      </ul>
      <p className={`text-xs ${sub}`}>
        Reviewed {coverage.reviewed} of {coverage.total_findings} findings ({Math.round(coverage.review_percent)}%).
      </p>
    </div>
  )
}
