import { cn } from '../../lib/format'

/** Small decorative shapes used sparingly in editorial sections. Purely visual (aria-hidden). */
export function Spark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 48 48" className={cn('pointer-events-none', className)} aria-hidden="true">
      <path d="M24 2c1.6 11.6 10.4 20.4 22 22-11.6 1.6-20.4 10.4-22 22-1.6-11.6-10.4-20.4-22-22C13.6 22.4 22.4 13.6 24 2Z" fill="var(--color-accent)" stroke="var(--color-line)" strokeWidth="2" strokeLinejoin="round" />
    </svg>
  )
}

export function QuoteTile({ className }: { className?: string }) {
  return (
    <div className={cn('pointer-events-none grid size-16 place-items-center rounded-2xl border-2 border-line bg-surface shadow-offset-sm', className)} aria-hidden="true">
      <span className="font-serif text-5xl leading-none text-accent italic">“</span>
    </div>
  )
}

export function CheckSticker({ className }: { className?: string }) {
  return (
    <div className={cn('pointer-events-none grid size-14 place-items-center rounded-full border-2 border-line bg-status-confirmed text-on-dark shadow-offset-sm', className)} aria-hidden="true">
      <svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round">
        <path d="m5 12 5 5 9-10" />
      </svg>
    </div>
  )
}
