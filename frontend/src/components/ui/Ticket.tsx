import { ArrowUpRight } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { cn } from '../../lib/format'

/** Ticket-style action card: off-white body, dashed perforation, orange stub with the call to action. */
export function Ticket({ eyebrow, title, body, cta, to, onClick, pending, className }: {
  eyebrow: string
  title: string
  body: ReactNode
  cta: string
  to?: string
  onClick?: () => void
  pending?: boolean
  className?: string
}) {
  const inner = (
    <>
      <span className="flex min-w-0 flex-1 flex-col gap-1.5 p-5">
        <span className="eyebrow text-[0.6875rem] text-accent-ink">{eyebrow}</span>
        <span className="font-display text-xl leading-tight font-bold text-ink">{title}</span>
        <span className="text-sm leading-snug text-muted">{body}</span>
      </span>
      <span className="ticket-divider my-3 shrink-0" aria-hidden="true" />
      <span className="flex w-28 shrink-0 flex-col items-center justify-center gap-2 rounded-r-[calc(var(--radius-card)-2px)] bg-accent px-3 text-center text-sm font-bold text-on-accent sm:w-32">
        <span>{pending ? 'Opening…' : cta}</span>
        <ArrowUpRight size={22} aria-hidden="true" className="transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5" />
      </span>
    </>
  )
  const cls = cn(
    'group flex w-full items-stretch overflow-hidden rounded-[var(--radius-card)] border-2 border-line bg-surface text-left shadow-offset transition-[transform,box-shadow] duration-200 hover:shadow-offset-lg',
    className,
  )
  if (to) return <Link to={to} className={cls}>{inner}</Link>
  return (
    <button type="button" onClick={onClick} disabled={pending} className={cls}>
      {inner}
    </button>
  )
}
