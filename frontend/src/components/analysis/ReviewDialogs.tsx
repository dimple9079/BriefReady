import { useState, type FormEvent } from 'react'
import { describeError, type ApiError } from '../../api/errors'
import type { ConflictResolveRequest, Evidence, Finding, FindingCreate, FindingReview, FindingStatus, FindingType, Message, Severity } from '../../api/types'
import { STATUS_ORDER, severityLabel, statusLabel, typeLabel } from '../../lib/labels'
import { Button } from '../ui/Button'
import { Dialog } from '../ui/Dialog'
import { SelectField, TextArea, TextField } from '../ui/Field'
import { Notice } from '../ui/Notice'

const EDITABLE_TYPES: FindingType[] = ['deliverable', 'feature', 'constraint', 'date', 'responsibility', 'vague_term', 'missing_decision']
const SEVERITIES: Severity[] = ['high', 'medium', 'low']

/**
 * Edit / relabel a finding. Sends `relabel` when only type or status change, otherwise `edit`.
 * Validation of allowed combinations is the backend's job; its error message is shown verbatim.
 */
export function EditFindingDialog({ finding, open, onClose, onSubmit, error, pending }: {
  finding: Finding
  open: boolean
  onClose: () => void
  onSubmit: (body: FindingReview) => void
  error: ApiError | null
  pending: boolean
}) {
  const isConflict = finding.type === 'conflict'
  const [title, setTitle] = useState(finding.title)
  const [statement, setStatement] = useState(finding.statement ?? '')
  const [type, setType] = useState<FindingType>(finding.type)
  const [status, setStatus] = useState<FindingStatus>(finding.status)
  const [severity, setSeverity] = useState<Severity>(finding.severity ?? 'medium')
  const [note, setNote] = useState(finding.reviewer_note ?? '')

  const submit = (e: FormEvent) => {
    e.preventDefault()
    const textChanged = title !== finding.title || statement !== (finding.statement ?? '') || severity !== (finding.severity ?? 'medium')
    const labelChanged = type !== finding.type || status !== finding.status
    const body: FindingReview = {
      action: !textChanged && labelChanged ? 'relabel' : 'edit',
      title: title !== finding.title ? title : null,
      statement: statement !== (finding.statement ?? '') ? statement : null,
      type: labelChanged ? type : null,
      status: labelChanged ? status : null,
      severity: severity !== (finding.severity ?? 'medium') ? severity : null,
      note: note !== (finding.reviewer_note ?? '') ? note : null,
    }
    onSubmit(body)
  }

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title={`Edit finding ${finding.id}`}
      description="Edited findings are marked as confirmed by you, not by the client."
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>Cancel</Button>
          <Button type="submit" form="edit-finding" loading={pending}>Save changes</Button>
        </>
      }
    >
      <form id="edit-finding" onSubmit={submit} className="flex flex-col gap-4">
        {error ? <Notice tone="error" title="Could not save">{describeError(error)}</Notice> : null}
        <TextField label="Title" value={title} onChange={(e) => setTitle(e.target.value)} required maxLength={500} />
        <TextArea label="Statement" rows={3} value={statement} onChange={(e) => setStatement(e.target.value)} maxLength={4000} />
        {isConflict ? (
          <p className="text-sm text-muted">Conflicts are settled with “Resolve conflict”, so their type and status can’t be changed here.</p>
        ) : (
          <div className="grid gap-4 sm:grid-cols-2">
            <SelectField label="Type" value={type} onChange={(e) => setType(e.target.value as FindingType)}>
              {EDITABLE_TYPES.map((t) => <option key={t} value={t}>{typeLabel[t]}</option>)}
            </SelectField>
            <SelectField label="Status" value={status} onChange={(e) => setStatus(e.target.value as FindingStatus)} hint="Vague terms and missing decisions can’t be confirmed. Change the type first.">
              {STATUS_ORDER.filter((s) => s !== 'conflict').map((s) => <option key={s} value={s}>{statusLabel[s]}</option>)}
            </SelectField>
          </div>
        )}
        <SelectField label="Priority" value={severity} onChange={(e) => setSeverity(e.target.value as Severity)}>
          {SEVERITIES.map((s) => <option key={s} value={s}>{severityLabel[s]}</option>)}
        </SelectField>
        <TextArea label="Reviewer note (optional)" rows={2} value={note} onChange={(e) => setNote(e.target.value)} />
      </form>
    </Dialog>
  )
}

export function AddFindingDialog({ open, onClose, onSubmit, error, pending, messages }: {
  open: boolean
  onClose: () => void
  onSubmit: (body: FindingCreate) => void
  error: ApiError | null
  pending: boolean
  messages: Message[]
}) {
  const [type, setType] = useState<FindingType>('feature')
  const [status, setStatus] = useState<FindingStatus>('confirmed')
  const [title, setTitle] = useState('')
  const [statement, setStatement] = useState('')
  const [severity, setSeverity] = useState<Severity>('medium')
  const [polarity, setPolarity] = useState<'include' | 'exclude'>('include')
  const [messageId, setMessageId] = useState('')
  const [quote, setQuote] = useState('')
  const [note, setNote] = useState('')

  const submit = (e: FormEvent) => {
    e.preventDefault()
    onSubmit({
      type,
      status,
      title: title.trim(),
      statement: statement.trim(),
      severity,
      polarity,
      evidence_message_id: quote.trim() && messageId ? messageId : null,
      evidence_quote: quote.trim() || null,
      note: note.trim() || null,
    })
  }

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title="Add a finding"
      description="Something the analysis missed. You can anchor it to an exact quote from the conversation."
      wide
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>Cancel</Button>
          <Button type="submit" form="add-finding" loading={pending} disabled={!title.trim()}>Add finding</Button>
        </>
      }
    >
      <form id="add-finding" onSubmit={submit} className="flex flex-col gap-4">
        {error ? <Notice tone="error" title="Could not add the finding">{describeError(error)}</Notice> : null}
        <TextField label="Title" value={title} onChange={(e) => setTitle(e.target.value)} required maxLength={500} placeholder="e.g. Online table booking" />
        <TextArea label="Statement (optional)" rows={2} value={statement} onChange={(e) => setStatement(e.target.value)} />
        <div className="grid gap-4 sm:grid-cols-4">
          <SelectField label="Type" value={type} onChange={(e) => setType(e.target.value as FindingType)}>
            {EDITABLE_TYPES.map((t) => <option key={t} value={t}>{typeLabel[t]}</option>)}
          </SelectField>
          <SelectField label="Status" value={status} onChange={(e) => setStatus(e.target.value as FindingStatus)}>
            {STATUS_ORDER.filter((s) => s !== 'conflict').map((s) => <option key={s} value={s}>{statusLabel[s]}</option>)}
          </SelectField>
          <SelectField label="Priority" value={severity} onChange={(e) => setSeverity(e.target.value as Severity)}>
            {SEVERITIES.map((s) => <option key={s} value={s}>{severityLabel[s]}</option>)}
          </SelectField>
          <SelectField label="Scope" value={polarity} onChange={(e) => setPolarity(e.target.value as 'include' | 'exclude')}>
            <option value="include">In scope</option>
            <option value="exclude">Out of scope</option>
          </SelectField>
        </div>
        <fieldset className="flex flex-col gap-3 rounded-2xl border-[1.5px] border-hairline p-4">
          <legend className="px-1 text-sm font-semibold">Evidence (optional)</legend>
          <SelectField label="Message" value={messageId} onChange={(e) => setMessageId(e.target.value)}>
            <option value="">Any message</option>
            {messages.map((m) => <option key={m.id} value={m.id}>{m.id}{m.sender ? ` · ${m.sender}` : ''}: {m.text.slice(0, 60)}</option>)}
          </SelectField>
          <TextArea label="Exact quote" rows={2} value={quote} onChange={(e) => setQuote(e.target.value)} hint="Must appear word for word in the conversation. The server checks it." />
        </fieldset>
        <TextArea label="Reviewer note (optional)" rows={2} value={note} onChange={(e) => setNote(e.target.value)} />
      </form>
    </Dialog>
  )
}

export function ResolveConflictDialog({ finding, evidenceById, open, onClose, onSubmit, error, pending }: {
  finding: Finding
  evidenceById: Map<string, Evidence>
  open: boolean
  onClose: () => void
  onSubmit: (body: ConflictResolveRequest) => void
  error: ApiError | null
  pending: boolean
}) {
  const sides = finding.conflict?.sides ?? []
  const [choice, setChoice] = useState<string>(finding.resolution?.chosen_evidence_id ?? finding.conflict?.suggested_evidence_id ?? sides[0]?.evidence_id ?? 'custom')
  const [text, setText] = useState(finding.resolution?.resolution_text ?? '')
  const [note, setNote] = useState(finding.resolution?.note ?? '')
  const submit = (e: FormEvent) => {
    e.preventDefault()
    onSubmit(
      choice === 'custom'
        ? { chosen_evidence_id: null, resolution_text: text.trim(), note: note.trim() || null }
        : { chosen_evidence_id: choice, resolution_text: null, note: note.trim() || null },
    )
  }
  return (
    <Dialog
      open={open}
      onClose={onClose}
      title="Resolve conflict"
      description={finding.title}
      wide
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>Cancel</Button>
          <Button type="submit" form="resolve-conflict" loading={pending} disabled={choice === 'custom' && !text.trim()}>Resolve</Button>
        </>
      }
    >
      <form id="resolve-conflict" onSubmit={submit} className="flex flex-col gap-4">
        {error ? <Notice tone="error" title="Could not resolve">{describeError(error)}</Notice> : null}
        <fieldset className="flex flex-col gap-2">
          <legend className="mb-2 text-sm font-semibold">Which statement is correct?</legend>
          {sides.map((s, i) => {
            const ev = evidenceById.get(s.evidence_id)
            return (
              <label key={s.evidence_id} className="flex cursor-pointer items-start gap-3 rounded-xl border-[1.5px] border-line bg-surface p-3 has-[:checked]:bg-accent-soft">
                <input type="radio" name="side" value={s.evidence_id} checked={choice === s.evidence_id} onChange={() => setChoice(s.evidence_id)} className="mt-1 accent-[var(--color-accent)]" />
                <span className="text-sm">
                  <span className="font-semibold">Side {String.fromCharCode(65 + i)}{s.value ? ` (${s.value})` : ''}</span>
                  {finding.conflict?.suggested_evidence_id === s.evidence_id ? <span className="ml-2 text-xs text-muted">Most recent statement</span> : null}
                  <span className="block italic">“{ev?.quote ?? s.evidence_id}”</span>
                  <span className="font-mono text-xs text-muted">{s.message_id}</span>
                </span>
              </label>
            )
          })}
          <label className="flex cursor-pointer items-start gap-3 rounded-xl border-[1.5px] border-line bg-surface p-3 has-[:checked]:bg-accent-soft">
            <input type="radio" name="side" value="custom" checked={choice === 'custom'} onChange={() => setChoice('custom')} className="mt-1 accent-[var(--color-accent)]" />
            <span className="text-sm font-semibold">Neither. I agreed something else with the client.</span>
          </label>
        </fieldset>
        {choice === 'custom' ? <TextArea label="Agreed resolution" rows={2} value={text} onChange={(e) => setText(e.target.value)} required /> : null}
        <TextArea label="Note (optional)" rows={2} value={note} onChange={(e) => setNote(e.target.value)} />
      </form>
    </Dialog>
  )
}
