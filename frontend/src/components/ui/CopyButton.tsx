import { Check, Copy } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { copyText } from '../../lib/clipboard'
import { Button, type ButtonSize, type ButtonVariant } from './Button'

/** Copies `text` and confirms in place. Announces the result to screen readers. */
export function CopyButton({ text, label = 'Copy', copiedLabel = 'Copied', variant = 'secondary', size = 'sm', disabled }: {
  text: string | null | undefined
  label?: string
  copiedLabel?: string
  variant?: ButtonVariant
  size?: ButtonSize
  disabled?: boolean
}) {
  const [state, setState] = useState<'idle' | 'copied' | 'failed'>('idle')
  const timer = useRef<number | undefined>(undefined)
  useEffect(() => () => window.clearTimeout(timer.current), [])
  const onClick = async () => {
    if (!text) return
    setState((await copyText(text)) ? 'copied' : 'failed')
    window.clearTimeout(timer.current)
    timer.current = window.setTimeout(() => setState('idle'), 2000)
  }
  return (
    <Button variant={variant} size={size} disabled={disabled || !text} onClick={() => void onClick()} icon={state === 'copied' ? <Check size={16} aria-hidden="true" /> : <Copy size={16} aria-hidden="true" />}>
      <span aria-live="polite">{state === 'copied' ? copiedLabel : state === 'failed' ? 'Copy failed' : label}</span>
    </Button>
  )
}
