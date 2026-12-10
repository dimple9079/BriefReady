import { MessageSquare } from 'lucide-react'
import type { ReactNode } from 'react'
import type { Question } from '../../api/types'
import { cn } from '../../lib/format'
import { priorityLabel } from '../../lib/labels'
import { EmptyState } from '../ui/EmptyState'

export function QuestionsList({ questions, renderActions }: { questions: Question[]; renderActions?: (q: Question) => ReactNode }) {
  if (questions.length === 0)
    return (
      <EmptyState icon={<MessageSquare size={28} aria-hidden="true" />} title="No questions to ask">
        Nothing is unclear, missing or contradictory enough to ask the client about.
      </EmptyState>
    )
  return (
    <ol className="flex flex-col gap-3">
      {questions.map((q, i) => (
        <li key={q.id} className={cn('card-flat flex flex-col gap-2 p-4', (q.answered || q.dismissed) && 'opacity-70')}>
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="font-mono font-semibold text-muted">Q{i + 1}</span>
            <span className={cn('rounded-full border-[1.5px] px-2 py-0.5 font-semibold', q.priority === 'P1' ? 'border-line bg-ink text-on-dark' : 'border-line')}>
              {priorityLabel[q.priority]}
            </span>
            <span className="text-muted">{q.category}</span>
            {q.answered ? <span className="font-semibold text-status-confirmed">Answered</span> : null}
            {q.dismissed ? <span className="font-semibold text-muted">Dismissed</span> : null}
          </div>
          <p className="text-[0.9375rem] leading-relaxed">{q.text}</p>
          {q.answer ? (
            <p className="rounded-xl bg-ivory px-3 py-2 text-sm">
              <span className="font-semibold">Answer:</span> {q.answer}
            </p>
          ) : null}
          {renderActions ? <div className="flex flex-wrap gap-2">{renderActions(q)}</div> : null}
        </li>
      ))}
    </ol>
  )
}
