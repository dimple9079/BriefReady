import { AlertTriangle, CheckCircle2, Info } from 'lucide-react'
import type { ReactNode } from 'react'
import { describeError, type ApiError } from '../../api/errors'
import { cn } from '../../lib/format'

type Tone = 'info' | 'error' | 'success' | 'warning'

const styles: Record<Tone, string> = {
  info: 'bg-surface border-line text-ink',
  error: 'bg-danger-soft border-danger text-ink',
  success: 'bg-status-confirmed-soft border-status-confirmed text-ink',
  warning: 'bg-status-unclear-soft border-status-unclear text-ink',
}

const icons: Record<Tone, ReactNode> = {
  info: <Info size={18} aria-hidden="true" className="shrink-0 text-muted" />,
  error: <AlertTriangle size={18} aria-hidden="true" className="shrink-0 text-danger" />,
  success: <CheckCircle2 size={18} aria-hidden="true" className="shrink-0 text-status-confirmed" />,
  warning: <AlertTriangle size={18} aria-hidden="true" className="shrink-0 text-status-unclear" />,
}

export function Notice({ tone = 'info', title, children, action, className }: { tone?: Tone; title?: string; children?: ReactNode; action?: ReactNode; className?: string }) {
  return (
    <div role={tone === 'error' ? 'alert' : 'status'} className={cn('flex items-start gap-3 rounded-2xl border-[1.5px] px-4 py-3 text-sm', styles[tone], className)}>
      {icons[tone]}
      <div className="min-w-0 flex-1">
        {title ? <p className="font-semibold">{title}</p> : null}
        {children ? <div className={cn(title && 'mt-0.5', 'text-[0.875rem] leading-relaxed')}>{children}</div> : null}
      </div>
      {action}
    </div>
  )
}

export function ErrorNotice({ error, title = 'Something went wrong', onRetry, className }: { error: ApiError; title?: string; onRetry?: () => void; className?: string }) {
  return (
    <Notice
      tone="error"
      title={title}
      className={className}
      action={
        onRetry ? (
          <button type="button" onClick={onRetry} className="shrink-0 rounded-full border-[1.5px] border-line bg-surface px-3 py-1 text-xs font-semibold hover:bg-ivory">
            Retry
          </button>
        ) : undefined
      }
    >
      {describeError(error)}
      {error.requestId ? <span className="mt-1 block font-mono text-xs text-muted">Request ID {error.requestId}</span> : null}
    </Notice>
  )
}
