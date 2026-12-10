import { useId, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from 'react'
import { cn } from '../../lib/format'

interface WrapProps {
  label: string
  hint?: ReactNode
  error?: string | null
  children: (id: string, describedBy: string | undefined) => ReactNode
  className?: string
}

function FieldWrap({ label, hint, error, children, className }: WrapProps) {
  const id = useId()
  const hintId = hint ? `${id}-hint` : undefined
  const errId = error ? `${id}-err` : undefined
  const describedBy = [hintId, errId].filter(Boolean).join(' ') || undefined
  return (
    <div className={cn('flex flex-col gap-1.5', className)}>
      <label htmlFor={id} className="text-sm font-semibold text-ink">
        {label}
      </label>
      {children(id, describedBy)}
      {hint ? (
        <p id={hintId} className="text-xs text-muted">
          {hint}
        </p>
      ) : null}
      {error ? (
        <p id={errId} className="text-sm font-medium text-danger" role="alert">
          {error}
        </p>
      ) : null}
    </div>
  )
}

type Common = { label: string; hint?: ReactNode; error?: string | null; wrapClassName?: string }

export function TextField({ label, hint, error, wrapClassName, className, ...rest }: Common & InputHTMLAttributes<HTMLInputElement>) {
  return (
    <FieldWrap label={label} hint={hint} error={error} className={wrapClassName}>
      {(id, d) => <input id={id} aria-describedby={d} aria-invalid={error ? true : undefined} className={cn('field min-h-11', className)} {...rest} />}
    </FieldWrap>
  )
}

export function TextArea({ label, hint, error, wrapClassName, className, ...rest }: Common & TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return (
    <FieldWrap label={label} hint={hint} error={error} className={wrapClassName}>
      {(id, d) => <textarea id={id} aria-describedby={d} aria-invalid={error ? true : undefined} className={cn('field leading-relaxed', className)} {...rest} />}
    </FieldWrap>
  )
}

export function SelectField({ label, hint, error, wrapClassName, className, children, ...rest }: Common & SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <FieldWrap label={label} hint={hint} error={error} className={wrapClassName}>
      {(id, d) => (
        <select id={id} aria-describedby={d} className={cn('field min-h-11 pr-8', className)} {...rest}>
          {children}
        </select>
      )}
    </FieldWrap>
  )
}
