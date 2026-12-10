import { forwardRef, type ButtonHTMLAttributes, type ReactNode } from 'react'
import { Link, type LinkProps } from 'react-router-dom'
import { cn } from '../../lib/format'
import { Spinner } from './Spinner'

export type ButtonVariant = 'primary' | 'secondary' | 'dark' | 'ghost' | 'danger'
export type ButtonSize = 'sm' | 'md' | 'lg'

const base =
  'inline-flex items-center justify-center gap-2 rounded-full border-2 border-line font-semibold whitespace-nowrap select-none ' +
  'transition-[transform,box-shadow,background-color,color] duration-150 ease-out ' +
  'disabled:cursor-not-allowed disabled:opacity-50 disabled:shadow-none disabled:translate-x-0 disabled:translate-y-0'

const variants: Record<ButtonVariant, string> = {
  primary:
    'bg-accent text-on-accent shadow-offset-sm hover:-translate-x-0.5 hover:-translate-y-0.5 hover:shadow-offset active:translate-x-0.5 active:translate-y-0.5 active:shadow-none',
  secondary:
    'bg-surface text-ink shadow-offset-sm hover:-translate-x-0.5 hover:-translate-y-0.5 hover:shadow-offset active:translate-x-0.5 active:translate-y-0.5 active:shadow-none',
  dark: 'bg-ink text-on-dark border-ink hover:bg-line active:translate-y-px',
  ghost: 'border-transparent bg-transparent text-ink hover:border-line hover:bg-surface active:translate-y-px',
  danger:
    'bg-surface text-danger border-danger hover:bg-danger hover:text-on-dark active:translate-y-px',
}

const sizes: Record<ButtonSize, string> = {
  sm: 'min-h-9 px-3.5 text-sm',
  md: 'min-h-11 px-5 text-[0.9375rem]',
  lg: 'min-h-13 px-7 text-base',
}

export function buttonClass(variant: ButtonVariant = 'primary', size: ButtonSize = 'md', extra?: string): string {
  return cn(base, variants[variant], sizes[size], extra)
}

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant
  size?: ButtonSize
  loading?: boolean
  icon?: ReactNode
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { variant = 'primary', size = 'md', loading = false, icon, className, children, disabled, type = 'button', ...rest },
  ref,
) {
  return (
    <button ref={ref} type={type} className={buttonClass(variant, size, className)} disabled={disabled || loading} aria-busy={loading || undefined} {...rest}>
      {loading ? <Spinner size={16} /> : icon}
      {children}
    </button>
  )
})

interface ButtonLinkProps extends LinkProps {
  variant?: ButtonVariant
  size?: ButtonSize
  icon?: ReactNode
}

export function ButtonLink({ variant = 'primary', size = 'md', icon, className, children, ...rest }: ButtonLinkProps) {
  return (
    <Link className={buttonClass(variant, size, typeof className === 'string' ? className : undefined)} {...rest}>
      {icon}
      {children}
    </Link>
  )
}
