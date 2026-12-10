import type { HTMLAttributes, ReactNode } from 'react'
import { cn } from '../../lib/format'

interface CardProps extends HTMLAttributes<HTMLElement> {
  as?: 'div' | 'section' | 'article' | 'aside' | 'li'
  flat?: boolean
  children: ReactNode
}

export function Card({ as: Tag = 'div', flat = false, className, children, ...rest }: CardProps) {
  return (
    <Tag className={cn(flat ? 'card-flat' : 'card', className)} {...rest}>
      {children}
    </Tag>
  )
}

export function SectionHeading({ eyebrow, title, description, action }: { eyebrow?: string; title: ReactNode; description?: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0">
        {eyebrow ? <p className="eyebrow mb-2 text-accent-ink">{eyebrow}</p> : null}
        <h2 className="text-2xl font-bold leading-tight sm:text-[1.75rem]">{title}</h2>
        {description ? <p className="mt-1.5 max-w-2xl text-[0.9375rem] text-muted">{description}</p> : null}
      </div>
      {action}
    </div>
  )
}
