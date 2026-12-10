import { cn } from '../../lib/format'

/** Radio-group style segmented control. */
export function Segmented<T extends string>({ label, value, options, onChange, size = 'md' }: {
  label: string
  value: T
  options: { value: T; label: string; count?: number }[]
  onChange: (v: T) => void
  size?: 'sm' | 'md'
}) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex flex-wrap gap-1 rounded-full border-[1.5px] border-line bg-surface p-1">
      {options.map((o) => {
        const active = o.value === value
        return (
          <button
            key={o.value}
            type="button"
            role="radio"
            aria-checked={active}
            onClick={() => onChange(o.value)}
            className={cn(
              'rounded-full font-semibold transition-colors',
              size === 'sm' ? 'min-h-8 px-3 text-xs' : 'min-h-9 px-4 text-sm',
              active ? 'bg-ink text-on-dark' : 'text-ink hover:bg-ivory',
            )}
          >
            {o.label}
            {o.count !== undefined ? <span className={cn('ml-1.5 tabular-nums', active ? 'text-on-dark-muted' : 'text-muted')}>{o.count}</span> : null}
          </button>
        )
      })}
    </div>
  )
}
