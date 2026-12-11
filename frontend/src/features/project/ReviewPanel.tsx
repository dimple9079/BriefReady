import { Ban, Check, Pencil, Plus, RotateCcw, Split } from 'lucide-react'
import { useMemo, useState } from 'react'
import { projectsApi } from '../../api/endpoints'
import type { AnalyzeResponse, ConflictResolveRequest, Finding, FindingCreate, FindingReview } from '../../api/types'
import { FindingsBoard } from '../../components/analysis/FindingsBoard'
import { MessageThread } from '../../components/analysis/MessageThread'
import { AddFindingDialog, EditFindingDialog, ResolveConflictDialog } from '../../components/analysis/ReviewDialogs'
import { Button } from '../../components/ui/Button'
import { ErrorNotice } from '../../components/ui/Notice'
import { useAction } from '../../lib/useAsync'

type Open = { kind: 'edit' | 'resolve'; finding: Finding } | { kind: 'add' } | null

/** Review workspace: every action calls the real review endpoints, then reloads the saved analysis. */
export function ReviewPanel({ projectId, analysis, canEdit, onChanged }: { projectId: string; analysis: AnalyzeResponse; canEdit: boolean; onChanged: () => Promise<void> }) {
  const [activeEvidence, setActiveEvidence] = useState<string | null>(null)
  const [open, setOpen] = useState<Open>(null)
  const [busyId, setBusyId] = useState<string | null>(null)
  const evidenceById = useMemo(() => new Map(analysis.evidence.map((e) => [e.id, e])), [analysis.evidence])

  const quick = useAction(async (f: Finding, body: FindingReview) => {
    setBusyId(f.id)
    try {
      await projectsApi.review(projectId, f.id, body)
      await onChanged()
    } finally {
      setBusyId(null)
    }
  })
  const edit = useAction(async (f: Finding, body: FindingReview) => {
    await projectsApi.review(projectId, f.id, body)
    await onChanged()
    setOpen(null)
  }, { exclusive: true })
  const add = useAction(async (body: FindingCreate) => {
    await projectsApi.addFinding(projectId, body)
    await onChanged()
    setOpen(null)
  }, { exclusive: true })
  const resolve = useAction(async (f: Finding, body: ConflictResolveRequest) => {
    await projectsApi.resolveConflict(projectId, f.id, body)
    await onChanged()
    setOpen(null)
  }, { exclusive: true })

  const actions = (f: Finding) => {
    if (!canEdit) return null
    const busy = busyId === f.id
    const state = f.review_state ?? 'pending'
    const isConflict = f.type === 'conflict'
    return (
      <>
        {isConflict ? (
          <Button size="sm" onClick={() => { resolve.clearError(); setOpen({ kind: 'resolve', finding: f }) }} icon={<Split size={15} aria-hidden="true" />}>
            {f.resolution ? 'Change resolution' : 'Resolve conflict'}
          </Button>
        ) : (
          <Button size="sm" variant={state === 'accepted' ? 'dark' : 'secondary'} disabled={busy || state === 'accepted' || state === 'added_by_user'} loading={busy && quick.pending} onClick={() => void quick.run(f, { action: 'accept' })} icon={<Check size={15} aria-hidden="true" />}>
            {state === 'accepted' ? 'Accepted' : 'Accept'}
          </Button>
        )}
        <Button size="sm" variant="secondary" disabled={busy} onClick={() => { edit.clearError(); setOpen({ kind: 'edit', finding: f }) }} icon={<Pencil size={15} aria-hidden="true" />}>
          Edit
        </Button>
        <Button size="sm" variant="secondary" disabled={busy || state === 'rejected'} onClick={() => void quick.run(f, { action: 'reject' })} icon={<Ban size={15} aria-hidden="true" />}>
          {isConflict ? 'Not a conflict' : 'Reject'}
        </Button>
        {state !== 'pending' && state !== 'added_by_user' ? (
          <Button size="sm" variant="ghost" disabled={busy} onClick={() => void quick.run(f, { action: 'reset' })} icon={<RotateCcw size={15} aria-hidden="true" />}>
            Undo review
          </Button>
        ) : null}
      </>
    )
  }

  return (
    <div className="grid gap-8 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
      <section aria-labelledby="thread-h" className="lg:sticky lg:top-24 lg:max-h-[calc(100dvh-7rem)] lg:overflow-y-auto lg:pr-1">
        <h2 id="thread-h" className="eyebrow mb-3 text-muted">Conversation · highlighted quotes are evidence</h2>
        <MessageThread messages={analysis.messages} evidence={analysis.evidence} activeEvidenceId={activeEvidence} onSelectEvidence={setActiveEvidence} />
      </section>
      <section aria-label="Findings" className="flex min-w-0 flex-col gap-4">
        {quick.error ? <ErrorNotice error={quick.error} title="Review action failed" /> : null}
        <FindingsBoard
          findings={analysis.findings}
          evidence={analysis.evidence}
          activeEvidenceId={activeEvidence}
          onSelectEvidence={setActiveEvidence}
          renderActions={actions}
          toolbar={
            canEdit ? (
              <Button size="sm" onClick={() => { add.clearError(); setOpen({ kind: 'add' }) }} icon={<Plus size={15} aria-hidden="true" />}>
                Add finding
              </Button>
            ) : undefined
          }
        />
      </section>
      {open?.kind === 'edit' ? (
        <EditFindingDialog key={open.finding.id} finding={open.finding} open onClose={() => setOpen(null)} onSubmit={(b) => void edit.run(open.finding, b)} error={edit.error} pending={edit.pending} />
      ) : null}
      {open?.kind === 'resolve' ? (
        <ResolveConflictDialog key={open.finding.id} finding={open.finding} evidenceById={evidenceById} open onClose={() => setOpen(null)} onSubmit={(b) => void resolve.run(open.finding, b)} error={resolve.error} pending={resolve.pending} />
      ) : null}
      {open?.kind === 'add' ? (
        <AddFindingDialog open onClose={() => setOpen(null)} onSubmit={(b) => void add.run(b)} error={add.error} pending={add.pending} messages={analysis.messages} />
      ) : null}
    </div>
  )
}
