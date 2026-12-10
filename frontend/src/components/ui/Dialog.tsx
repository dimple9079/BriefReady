import { X } from 'lucide-react'
import { useEffect, useRef, type ReactNode } from 'react'

/** Accessible modal built on the native <dialog> element (focus trap, Escape to close). */
export function Dialog({ open, onClose, title, description, children, footer, wide = false }: {
  open: boolean
  onClose: () => void
  title: string
  description?: ReactNode
  children: ReactNode
  footer?: ReactNode
  wide?: boolean
}) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const el = ref.current
    if (!el) return
    if (open && !el.open) el.showModal()
    if (!open && el.open) el.close()
  }, [open])
  return (
    <dialog
      ref={ref}
      onClose={onClose}
      onCancel={(e) => {
        e.preventDefault()
        onClose()
      }}
      aria-labelledby="dialog-title"
      className={`m-auto w-[calc(100%-2rem)] ${wide ? 'max-w-3xl' : 'max-w-lg'} rounded-[var(--radius-panel)] border-2 border-line bg-surface p-0 text-ink shadow-offset-lg backdrop:bg-ink/60`}
    >
      {open ? (
        <div className="flex max-h-[85dvh] flex-col">
          <header className="flex items-start justify-between gap-4 border-b-[1.5px] border-line px-6 py-4">
            <div>
              <h2 id="dialog-title" className="text-xl font-bold">
                {title}
              </h2>
              {description ? <p className="mt-1 text-sm text-muted">{description}</p> : null}
            </div>
            <button type="button" onClick={onClose} aria-label="Close dialog" className="-mr-2 grid size-10 place-items-center rounded-full hover:bg-ivory">
              <X size={20} aria-hidden="true" />
            </button>
          </header>
          <div className="overflow-y-auto px-6 py-5">{children}</div>
          {footer ? <footer className="flex flex-wrap justify-end gap-3 border-t-[1.5px] border-line px-6 py-4">{footer}</footer> : null}
        </div>
      ) : null}
    </dialog>
  )
}
