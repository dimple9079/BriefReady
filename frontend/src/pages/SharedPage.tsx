import { Eye } from 'lucide-react'
import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { sharedApi } from '../api/endpoints'
import { BriefDocument } from '../components/analysis/BriefDocument'
import { CoverageMeter } from '../components/analysis/CoverageMeter'
import { FindingsBoard } from '../components/analysis/FindingsBoard'
import { MessageThread } from '../components/analysis/MessageThread'
import { EmptyState, SkeletonCard } from '../components/ui/EmptyState'
import { ErrorNotice } from '../components/ui/Notice'
import { Segmented } from '../components/ui/Segmented'
import { useAsync } from '../lib/useAsync'

type Tab = 'brief' | 'findings'

/**
 * Read-only view behind a share link. GET /api/v1/shared/{token} returns no `evidence` list (docs/DECISIONS.md D-020),
 * so finding cards here cannot show quotes; the brief tab carries the verbatim quotes for every confirmed item.
 */
export function SharedPage() {
  const { token = '' } = useParams()
  const shared = useAsync(() => sharedApi.get(token), [token])
  const [tab, setTab] = useState<Tab>('brief')

  if (shared.error) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-20">
        <ErrorNotice error={shared.error} title={shared.error.status === 404 || shared.error.status === 410 ? 'This share link is invalid, expired or revoked' : 'Could not open the shared brief'} />
      </div>
    )
  }
  if (!shared.data) {
    return (
      <div className="mx-auto flex max-w-5xl flex-col gap-4 px-4 py-12">
        <SkeletonCard lines={2} />
        <SkeletonCard lines={8} />
      </div>
    )
  }
  const d = shared.data
  const name = typeof d.project.name === 'string' ? d.project.name : 'Shared project'
  return (
    <div>
      <section data-band className="bg-ink text-on-dark">
        <div className="mx-auto grid max-w-7xl gap-8 px-4 py-10 sm:px-6 lg:grid-cols-[minmax(0,1fr)_26rem] lg:items-end">
          <div>
            <p className="eyebrow mb-3 flex items-center gap-2 text-accent">
              <Eye size={14} aria-hidden="true" /> Shared with you · read-only
            </p>
            <h1 className="text-3xl leading-tight font-bold sm:text-5xl">{name}</h1>
            {typeof d.project.description === 'string' && d.project.description ? <p className="mt-2 max-w-xl text-on-dark-muted">{d.project.description}</p> : null}
          </div>
          {d.coverage ? (
            <div className="rounded-[var(--radius-panel)] border-2 border-on-dark-muted p-5">
              <CoverageMeter coverage={d.coverage} dark />
            </div>
          ) : null}
        </div>
      </section>
      <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
        {!d.brief ? (
          <EmptyState title="Nothing to show yet">The project owner hasn’t analysed this conversation yet.</EmptyState>
        ) : (
          <div className="flex flex-col gap-6">
            <Segmented<Tab> label="Shared view" value={tab} onChange={setTab} options={[{ value: 'brief', label: 'Brief' }, { value: 'findings', label: 'Findings & conversation', count: d.findings.length }]} />
            {tab === 'brief' ? (
              <div className="mx-auto w-full max-w-4xl">
                <BriefDocument brief={d.brief} />
              </div>
            ) : (
              <div className="grid gap-8 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
                <section aria-label="Conversation" className="lg:sticky lg:top-24 lg:max-h-[calc(100dvh-7rem)] lg:overflow-y-auto">
                  <MessageThread messages={d.messages} evidence={[]} activeEvidenceId={null} />
                </section>
                <FindingsBoard findings={d.findings} evidence={[]} activeEvidenceId={null} evidenceUnavailable />
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
