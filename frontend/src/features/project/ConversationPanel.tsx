import { Plus, RefreshCw } from 'lucide-react'
import { useState } from 'react'
import { projectsApi } from '../../api/endpoints'
import type { ConversationOut, Tone } from '../../api/types'
import { ConversationComposer, draftIsEmpty, draftToPayload, type ConversationDraft } from '../../components/analysis/ConversationComposer'
import { MessageThread } from '../../components/analysis/MessageThread'
import { Button } from '../../components/ui/Button'
import { Card, SectionHeading } from '../../components/ui/Card'
import { EmptyState } from '../../components/ui/EmptyState'
import { ErrorNotice, Notice } from '../../components/ui/Notice'
import { Segmented } from '../../components/ui/Segmented'
import { useAction } from '../../lib/useAsync'

type Mode = 'append' | 'replace'

export function ConversationPanel({ projectId, conversation, hasAnalysis, canEdit, tone, llmAvailable, onChanged }: {
  projectId: string
  conversation: ConversationOut | null
  hasAnalysis: boolean
  canEdit: boolean
  tone: Tone
  llmAvailable: boolean
  /** `carried` is the number of review decisions carried over when an analysis ran. */
  onChanged: (analysed: boolean, carried?: number) => Promise<void>
}) {
  const [mode, setMode] = useState<Mode>('append')
  const [draft, setDraft] = useState<ConversationDraft>({ mode: 'messages', messages: [{ text: '', sender: 'Client' }] })
  const [composerKey, setComposerKey] = useState(0)
  const [preserve, setPreserve] = useState(true)
  const [useLlm, setUseLlm] = useState(false)
  const [carried, setCarried] = useState<number | null>(null)
  const messages = conversation?.messages ?? []

  const save = useAction(async () => {
    const payload = draftToPayload(draft)
    if (mode === 'append') {
      await projectsApi.appendMessages(projectId, payload.messages ?? [])
    } else {
      await projectsApi.replaceConversation(projectId, payload)
    }
    setDraft({ mode: 'messages', messages: [{ text: '', sender: 'Client' }] })
    setComposerKey((k) => k + 1)
    await onChanged(false)
  }, { exclusive: true })
  const analyse = useAction(async () => {
    const r = await projectsApi.analyze(projectId, { use_llm: llmAvailable && useLlm, tone, create_version: true, preserve_review: preserve })
    setCarried(r.carried_over_reviews ?? 0)
    await onChanged(true, r.carried_over_reviews ?? 0)
  }, { exclusive: true })

  return (
    <div className="grid gap-10 lg:grid-cols-[minmax(0,6fr)_minmax(0,6fr)]">
      <section className="flex flex-col gap-4">
        <SectionHeading eyebrow="Source of truth" title="Saved conversation" description={`${messages.length} message${messages.length === 1 ? '' : 's'}. Message IDs never change, so evidence stays traceable.`} />
        <MessageThread
          messages={messages}
          evidence={[]}
          activeEvidenceId={null}
          emptyHint={<EmptyState title="No messages yet">Add the client’s messages to analyse them.</EmptyState>}
        />
      </section>
      {canEdit ? (
        <section className="flex flex-col gap-6">
          <Card className="flex flex-col gap-4 p-5">
            <h2 className="text-xl font-bold">Update the conversation</h2>
            <Segmented<Mode> label="Update mode" size="sm" value={mode} onChange={(m) => { setMode(m); setDraft(m === 'append' ? { mode: 'messages', messages: [{ text: '', sender: 'Client' }] } : { mode: 'paste', rawText: '' }); setComposerKey((k) => k + 1) }} options={[{ value: 'append', label: 'Add new messages' }, { value: 'replace', label: 'Replace everything' }]} />
            {mode === 'replace' ? <Notice tone="warning">Replacing removes all saved messages. Re-analyse afterwards; reviews only carry over where the same evidence still exists.</Notice> : null}
            <ConversationComposer key={composerKey} draft={draft} onChange={setDraft} disabled={save.pending} messagesOnly={mode === 'append'} />
            {save.error ? <ErrorNotice error={save.error} title="Could not save messages" /> : null}
            <Button className="self-start" onClick={() => void save.run()} loading={save.pending} disabled={draftIsEmpty(draft)} icon={<Plus size={16} aria-hidden="true" />}>
              {mode === 'append' ? 'Add messages' : 'Replace conversation'}
            </Button>
          </Card>
          <Card flat className="flex flex-col gap-4 p-5">
            <h2 className="text-xl font-bold">{hasAnalysis ? 'Re-analyse' : 'Analyse'}</h2>
            <p className="text-sm text-muted">Runs the analysis on the saved conversation and records a new version.</p>
            {hasAnalysis ? (
              <label className="flex items-start gap-3 text-sm">
                <input type="checkbox" checked={preserve} onChange={(e) => setPreserve(e.target.checked)} className="mt-0.5 size-4 accent-[var(--color-accent)]" />
                <span>
                  <span className="font-semibold">Keep my review decisions</span>
                  <span className="block text-muted">Carries over accepted, edited and rejected findings, resolutions, answers and checklist ticks where the same evidence still exists.</span>
                </span>
              </label>
            ) : null}
            {llmAvailable ? (
              <label className="flex items-start gap-3 text-sm">
                <input type="checkbox" checked={useLlm} onChange={(e) => setUseLlm(e.target.checked)} className="mt-0.5 size-4 accent-[var(--color-accent)]" />
                <span>
                  <span className="font-semibold">Use the AI step</span>
                  <span className="block text-muted">Sends the conversation to this server’s configured AI provider.</span>
                </span>
              </label>
            ) : (
              <p className="text-xs text-muted">Rules-only server: nothing is sent to an AI provider.</p>
            )}
            {analyse.error ? <ErrorNotice error={analyse.error} title="Analysis failed" /> : null}
            {carried !== null && !analyse.pending ? <Notice tone="success">Analysis saved. {carried} review decision{carried === 1 ? '' : 's'} carried over.</Notice> : null}
            <Button className="self-start" variant="dark" onClick={() => void analyse.run()} loading={analyse.pending} disabled={messages.length === 0} icon={<RefreshCw size={16} aria-hidden="true" />}>
              {hasAnalysis ? 'Re-analyse conversation' : 'Analyse conversation'}
            </Button>
          </Card>
        </section>
      ) : (
        <Notice>You have view access to this project. Ask the owner for editor access to change the conversation.</Notice>
      )}
    </div>
  )
}
