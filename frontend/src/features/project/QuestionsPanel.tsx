import { Check, Copy, Plus, Trash2, Undo2, X } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { projectsApi } from '../../api/endpoints'
import type { Question, Tone } from '../../api/types'
import { QuestionsList } from '../../components/analysis/QuestionsList'
import { Button } from '../../components/ui/Button'
import { SectionHeading } from '../../components/ui/Card'
import { SkeletonCard } from '../../components/ui/EmptyState'
import { TextField } from '../../components/ui/Field'
import { ErrorNotice } from '../../components/ui/Notice'
import { Segmented } from '../../components/ui/Segmented'
import { toneLabel } from '../../lib/labels'
import { useAction, useAsync } from '../../lib/useAsync'

export function QuestionsPanel({ projectId, defaultTone, canEdit, onChanged }: { projectId: string; defaultTone: Tone; canEdit: boolean; onChanged: () => void }) {
  const [tone, setTone] = useState<Tone>(defaultTone)
  const questions = useAsync(() => projectsApi.questions(projectId, tone), [projectId, tone])
  const checklist = useAsync(() => projectsApi.checklist(projectId), [projectId])
  const [answering, setAnswering] = useState<string | null>(null)
  const [answer, setAnswer] = useState('')
  const [newItem, setNewItem] = useState('')
  const [copied, setCopied] = useState(false)

  const updateQ = useAction(async (q: Question, body: Parameters<typeof projectsApi.updateQuestion>[2]) => {
    await projectsApi.updateQuestion(projectId, q.id, body)
    await questions.reload()
    setAnswering(null)
    onChanged()
  })
  const check = useAction(async (fn: () => Promise<unknown>) => {
    await fn()
    await checklist.reload()
  })

  const copyAll = async () => {
    const open = (questions.data?.items ?? []).filter((q) => !q.answered && !q.dismissed)
    try {
      await navigator.clipboard.writeText(open.map((q, i) => `${i + 1}. ${q.text}`).join('\n'))
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    } catch {
      setCopied(false)
    }
  }

  const addItem = (e: FormEvent) => {
    e.preventDefault()
    const label = newItem.trim()
    if (!label) return
    void check.run(() => projectsApi.addChecklistItem(projectId, label)).then(() => setNewItem(''))
  }

  return (
    <div className="grid gap-10 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
      <section className="flex flex-col gap-4">
        <SectionHeading
          eyebrow="Ask the client"
          title="Questions"
          description="Generated from unclear, missing and conflicting findings, highest priority first. Both tones say the same thing."
          action={
            <Button variant="secondary" size="sm" onClick={() => void copyAll()} icon={copied ? <Check size={15} aria-hidden="true" /> : <Copy size={15} aria-hidden="true" />} disabled={!questions.data?.items.length}>
              {copied ? 'Copied' : 'Copy open questions'}
            </Button>
          }
        />
        <Segmented<Tone> label="Question tone" size="sm" value={tone} onChange={setTone} options={[{ value: 'formal', label: toneLabel.formal }, { value: 'short', label: toneLabel.short }]} />
        {updateQ.error ? <ErrorNotice error={updateQ.error} title="Could not update the question" /> : null}
        {questions.loading && !questions.data ? (
          <SkeletonCard lines={3} />
        ) : questions.error ? (
          <ErrorNotice error={questions.error} onRetry={() => void questions.reload()} />
        ) : (
          <QuestionsList
            questions={questions.data?.items ?? []}
            renderActions={
              canEdit
                ? (q) =>
                    answering === q.id ? (
                      <form
                        className="flex w-full flex-col gap-2 sm:flex-row sm:items-end"
                        onSubmit={(e) => {
                          e.preventDefault()
                          void updateQ.run(q, { answered: true, answer: answer.trim() || null })
                        }}
                      >
                        <TextField wrapClassName="flex-1" label="Client’s answer" value={answer} onChange={(e) => setAnswer(e.target.value)} autoFocus />
                        <div className="flex gap-2">
                          <Button type="submit" size="sm" loading={updateQ.pending}>Save</Button>
                          <Button size="sm" variant="ghost" onClick={() => setAnswering(null)}>Cancel</Button>
                        </div>
                      </form>
                    ) : q.answered || q.dismissed ? (
                      <Button size="sm" variant="ghost" onClick={() => void updateQ.run(q, q.answered ? { answered: false } : { dismissed: false })} icon={<Undo2 size={15} aria-hidden="true" />}>
                        Reopen
                      </Button>
                    ) : (
                      <>
                        <Button size="sm" variant="secondary" onClick={() => { setAnswer(''); setAnswering(q.id) }} icon={<Check size={15} aria-hidden="true" />}>
                          Record answer
                        </Button>
                        <Button size="sm" variant="ghost" onClick={() => void updateQ.run(q, { dismissed: true })} icon={<X size={15} aria-hidden="true" />}>
                          Dismiss
                        </Button>
                      </>
                    )
                : undefined
            }
          />
        )}
      </section>

      <section className="flex flex-col gap-4">
        <SectionHeading eyebrow="Track delivery" title="Deliverables checklist" description={checklist.data ? `${checklist.data.done} of ${checklist.data.total} done` : undefined} />
        {check.error ? <ErrorNotice error={check.error} title="Checklist update failed" /> : null}
        {checklist.loading && !checklist.data ? (
          <SkeletonCard lines={4} />
        ) : checklist.error ? (
          <ErrorNotice error={checklist.error} onRetry={() => void checklist.reload()} />
        ) : (
          <div className="card-flat flex flex-col p-2">
            {(checklist.data?.items ?? []).length === 0 ? <p className="p-3 text-sm text-muted">Confirmed deliverables and features appear here.</p> : null}
            <ul>
              {(checklist.data?.items ?? []).map((it) => (
                <li key={it.id} className="flex items-center gap-3 rounded-xl px-3 py-2 hover:bg-ivory">
                  <input
                    id={`chk-${it.id}`}
                    type="checkbox"
                    checked={it.done}
                    disabled={!canEdit}
                    onChange={(e) => void check.run(() => projectsApi.updateChecklistItem(projectId, it.id, { done: e.target.checked }))}
                    className="size-5 accent-[var(--color-ink)]"
                  />
                  <label htmlFor={`chk-${it.id}`} className={`flex-1 text-sm ${it.done ? 'text-muted line-through' : ''}`}>
                    {it.label}
                    {it.added_by_user ? <span className="ml-2 text-xs text-muted no-underline">added by you</span> : null}
                  </label>
                  {canEdit && it.added_by_user ? (
                    <button type="button" aria-label={`Remove ${it.label}`} className="grid size-9 place-items-center rounded-full hover:bg-surface" onClick={() => void check.run(() => projectsApi.removeChecklistItem(projectId, it.id))}>
                      <Trash2 size={15} aria-hidden="true" />
                    </button>
                  ) : null}
                </li>
              ))}
            </ul>
            {canEdit ? (
              <form onSubmit={addItem} className="mt-2 flex items-end gap-2 border-t-[1.5px] border-hairline p-2 pt-3">
                <TextField wrapClassName="flex-1" label="Add checklist item" value={newItem} onChange={(e) => setNewItem(e.target.value)} placeholder="e.g. Hand over domain access" />
                <Button type="submit" size="md" variant="secondary" disabled={!newItem.trim()} loading={check.pending} aria-label="Add checklist item" icon={<Plus size={16} aria-hidden="true" />} />
              </form>
            ) : null}
          </div>
        )}
      </section>
    </div>
  )
}
