import { Ban, Check, CircleCheck, CircleDashed, CircleQuestionMark, Pencil, Plus, Split, Clock } from 'lucide-react'
import type { FindingStatus, ReviewState } from '../../api/types'
import { cn } from '../../lib/format'
import { reviewLabel, statusHint, statusLabel } from '../../lib/labels'

const statusStyle: Record<FindingStatus, string> = {
  confirmed: 'bg-status-confirmed-soft text-status-confirmed border-status-confirmed',
  unclear: 'bg-status-unclear-soft text-status-unclear border-status-unclear',
  missing: 'bg-status-missing-soft text-status-missing border-status-missing border-dashed',
  conflict: 'bg-status-conflict-soft text-status-conflict border-status-conflict',
}

const statusIcon = {
  confirmed: CircleCheck,
  unclear: CircleQuestionMark,
  missing: CircleDashed,
  conflict: Split,
} satisfies Record<FindingStatus, unknown>

/** Status is always conveyed by icon + text + colour, never colour alone. */
export function StatusBadge({ status, size = 'md' }: { status: FindingStatus; size?: 'sm' | 'md' }) {
  const Icon = statusIcon[status]
  return (
    <span
      title={statusHint[status]}
      className={cn(
        'inline-flex items-center gap-1 rounded-full border-[1.5px] font-semibold whitespace-nowrap',
        size === 'sm' ? 'px-2 py-0.5 text-[0.6875rem]' : 'px-2.5 py-0.5 text-xs',
        statusStyle[status],
      )}
    >
      <Icon size={size === 'sm' ? 12 : 14} aria-hidden="true" strokeWidth={2.5} />
      {statusLabel[status]}
    </span>
  )
}

export function StatusIcon({ status, size = 16 }: { status: FindingStatus; size?: number }) {
  const Icon = statusIcon[status]
  return <Icon size={size} aria-hidden="true" strokeWidth={2.5} />
}

const reviewIcon = { pending: Clock, accepted: Check, edited: Pencil, rejected: Ban, added_by_user: Plus } satisfies Record<ReviewState, unknown>

export function ReviewBadge({ state }: { state: ReviewState }) {
  const Icon = reviewIcon[state]
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 rounded-full border-[1.5px] px-2 py-0.5 text-[0.6875rem] font-semibold whitespace-nowrap',
        state === 'pending' ? 'border-hairline text-muted' : state === 'rejected' ? 'border-line bg-surface text-ink' : 'border-line bg-ink text-on-dark',
      )}
    >
      <Icon size={12} aria-hidden="true" strokeWidth={2.5} />
      {reviewLabel[state]}
    </span>
  )
}
