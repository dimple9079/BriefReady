import { ArrowLeft, Settings2, Trash2 } from 'lucide-react'
import { useCallback, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { projectsApi } from '../api/endpoints'
import { ApiError } from '../api/errors'
import type { ProjectAnalysisOut } from '../api/types'
import { CoverageMeter } from '../components/analysis/CoverageMeter'
import { ModeBadge } from '../components/analysis/ModeBadge'
import { Button, ButtonLink } from '../components/ui/Button'
import { Dialog } from '../components/ui/Dialog'
import { EmptyState, SkeletonCard } from '../components/ui/EmptyState'
import { ErrorNotice, Notice } from '../components/ui/Notice'
import { BriefPanel } from '../features/project/BriefPanel'
import { ConversationPanel } from '../features/project/ConversationPanel'
import { QuestionsPanel } from '../features/project/QuestionsPanel'
import { ProjectSettingsDialog } from '../features/project/ProjectSettingsDialog'
import { ReviewPanel } from '../features/project/ReviewPanel'
import { SharingPanel } from '../features/project/SharingPanel'
import { VersionsPanel } from '../features/project/VersionsPanel'
import { WebhooksPanel } from '../features/project/WebhooksPanel'
import { cn, formatDate } from '../lib/format'
import { projectTypeLabel, roleLabel } from '../lib/labels'
import { useAction, useAsync } from '../lib/useAsync'
import { useHealth } from '../lib/useHealth'

const TABS = [
  { id: 'review', label: 'Review' },
  { id: 'brief', label: 'Brief & export' },
  { id: 'questions', label: 'Questions & checklist' },
  { id: 'conversation', label: 'Conversation' },
  { id: 'versions', label: 'Versions' },
  { id: 'sharing', label: 'Sharing' },
  { id: 'webhooks', label: 'Webhooks', ownerOnly: true },
] as const
type TabId = (typeof TABS)[number]['id']

async function loadAnalysis(id: string): Promise<ProjectAnalysisOut | null> {
  try {
    return await projectsApi.analysis(id)
  } catch (e) {
    if (e instanceof ApiError && e.code === 'no_analysis') return null
    throw e
  }
}

export function ProjectPage() {
  const { projectId = '' } = useParams()
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const health = useHealth()
  const project = useAsync(() => projectsApi.get(projectId), [projectId])
  const analysis = useAsync(() => loadAnalysis(projectId), [projectId])
  const conversation = useAsync(() => projectsApi.conversation(projectId), [projectId])
  const [confirmDelete, setConfirmDelete] = useState(false)
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [briefKey, setBriefKey] = useState(0)
  // Shown once on the Review tab after a (re-)analysis, so the reviewer sees that decisions were kept.
  const [carriedNotice, setCarriedNotice] = useState<number | null>(null)

  const role = project.data?.role ?? 'viewer'
  const canEdit = role === 'owner' || role === 'editor'
  const tabs = TABS.filter((t) => !('ownerOnly' in t) || role === 'owner')
  const requested = params.get('tab') as TabId | null
  const hasAnalysis = analysis.data !== null && analysis.data !== undefined
  const tab: TabId = requested && tabs.some((t) => t.id === requested) ? requested : hasAnalysis ? 'review' : 'conversation'

  const refreshAll = useCallback(async () => {
    await Promise.all([analysis.reload(), project.reload()])
    setBriefKey((k) => k + 1)
  }, [analysis, project])

  const remove = useAction(async () => {
    await projectsApi.remove(projectId)
    navigate('/projects')
  }, { exclusive: true })

  if (project.error) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-16">
        <ErrorNotice error={project.error} title={project.error.status === 404 ? 'Project not found' : 'Could not load the project'} onRetry={() => void project.reload()} />
        <ButtonLink to="/projects" variant="secondary" className="mt-6" icon={<ArrowLeft size={16} aria-hidden="true" />}>
          All projects
        </ButtonLink>
      </div>
    )
  }
  if (!project.data) {
    return (
      <div className="mx-auto flex max-w-7xl flex-col gap-4 px-4 py-10">
        <SkeletonCard lines={2} />
        <SkeletonCard lines={6} />
      </div>
    )
  }
  const p = project.data
  const a = analysis.data?.analysis

  return (
    <div>
      <section data-band className="bg-ink text-on-dark">
        <div className="mx-auto grid max-w-7xl gap-8 px-4 pt-8 pb-10 sm:px-6 lg:grid-cols-[minmax(0,1fr)_26rem] lg:items-end">
          <div className="min-w-0">
            <Link to="/projects" className="mb-4 inline-flex items-center gap-1.5 text-sm text-on-dark-muted hover:text-on-dark">
              <ArrowLeft size={15} aria-hidden="true" /> All projects
            </Link>
            <h1 className="text-3xl leading-tight font-bold break-words sm:text-5xl">{p.name}</h1>
            {p.description ? <p className="mt-2 max-w-xl text-on-dark-muted">{p.description}</p> : null}
            <p className="mt-3 text-sm text-on-dark-muted">
              {projectTypeLabel[p.project_type]} · {p.message_count} messages · your role: {roleLabel[p.role]} · updated {formatDate(p.updated_at)}
            </p>
            <div className="mt-4 flex flex-wrap items-center gap-3">
              {a ? <ModeBadge mode={a.analysis_mode} llm={a.llm} /> : null}
              {canEdit ? (
                <button type="button" onClick={() => setSettingsOpen(true)} className="inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold text-on-dark-muted hover:bg-line hover:text-on-dark">
                  <Settings2 size={14} aria-hidden="true" /> Settings
                </button>
              ) : null}
              {role === 'owner' ? (
                <button type="button" onClick={() => setConfirmDelete(true)} className="inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold text-on-dark-muted hover:bg-line hover:text-on-dark">
                  <Trash2 size={14} aria-hidden="true" /> Delete project
                </button>
              ) : null}
            </div>
          </div>
          {a ? (
            <div className="rounded-[var(--radius-panel)] border-2 border-on-dark-muted p-5">
              <CoverageMeter coverage={a.coverage} dark />
            </div>
          ) : null}
        </div>
      </section>

      <nav aria-label="Project sections" className="sticky top-[4.75rem] z-30 border-b-2 border-line bg-canvas/95 backdrop-blur">
        <ul className="mx-auto flex max-w-7xl gap-1 overflow-x-auto px-4 py-2 sm:px-6">
          {tabs.map((t) => (
            <li key={t.id}>
              <button
                type="button"
                aria-current={tab === t.id ? 'page' : undefined}
                onClick={() => { setCarriedNotice(null); setParams({ tab: t.id }, { replace: true }) }}
                className={cn('min-h-10 rounded-full px-4 text-sm font-semibold whitespace-nowrap transition-colors', tab === t.id ? 'bg-ink text-on-dark' : 'hover:bg-surface')}
              >
                {t.label}
              </button>
            </li>
          ))}
        </ul>
      </nav>

      <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
        {analysis.error ? <ErrorNotice error={analysis.error} title="Could not load the analysis" onRetry={() => void analysis.reload()} className="mb-6" /> : null}
        {(tab === 'review' || tab === 'brief' || tab === 'questions') && !a ? (
          analysis.loading ? (
            <SkeletonCard lines={6} />
          ) : (
            <EmptyState
              title="Not analysed yet"
              action={canEdit ? <Button onClick={() => setParams({ tab: 'conversation' })}>Go to conversation</Button> : undefined}
            >
              Add the client’s messages and run the analysis to see findings, questions and the brief.
            </EmptyState>
          )
        ) : null}
        {tab === 'review' && a && carriedNotice !== null ? (
          <Notice tone="success" className="mb-6">
            Analysis saved as a new version. {carriedNotice} review decision{carriedNotice === 1 ? '' : 's'} carried over.{' '}
            <button type="button" className="font-semibold underline" onClick={() => setCarriedNotice(null)}>Dismiss</button>
          </Notice>
        ) : null}
        {tab === 'review' && a ? <ReviewPanel projectId={p.id} analysis={a} canEdit={canEdit} onChanged={refreshAll} /> : null}
        {tab === 'brief' && a ? <BriefPanel key={briefKey} projectId={p.id} defaultTone={p.tone} /> : null}
        {tab === 'questions' && a ? <QuestionsPanel projectId={p.id} defaultTone={p.tone} canEdit={canEdit} onChanged={() => void refreshAll()} /> : null}
        {tab === 'conversation' ? (
          conversation.error ? (
            <ErrorNotice error={conversation.error} onRetry={() => void conversation.reload()} />
          ) : (
            <ConversationPanel
              projectId={p.id}
              conversation={conversation.data}
              hasAnalysis={hasAnalysis}
              canEdit={canEdit}
              tone={p.tone}
              llmAvailable={health.data?.llm_configured ?? false}
              onChanged={async (analysed, carried) => {
                await Promise.all([conversation.reload(), refreshAll()])
                if (analysed) {
                  setCarriedNotice(carried ?? 0)
                  setParams({ tab: 'review' })
                }
              }}
            />
          )
        ) : null}
        {tab === 'versions' ? <VersionsPanel projectId={p.id} canEdit={canEdit} /> : null}
        {tab === 'sharing' ? <SharingPanel projectId={p.id} role={role} /> : null}
        {tab === 'webhooks' && role === 'owner' ? <WebhooksPanel projectId={p.id} /> : null}
      </div>

      {settingsOpen ? (
        <ProjectSettingsDialog
          project={p}
          open={settingsOpen}
          onClose={() => setSettingsOpen(false)}
          onSaved={() => {
            void refreshAll()
            void conversation.reload()
          }}
        />
      ) : null}

      <Dialog
        open={confirmDelete}
        onClose={() => setConfirmDelete(false)}
        title="Delete this project?"
        description="The conversation, analysis, reviews, versions and share links are removed permanently."
        footer={
          <>
            <Button variant="ghost" onClick={() => setConfirmDelete(false)}>Cancel</Button>
            <Button variant="danger" loading={remove.pending} onClick={() => void remove.run()}>Delete project</Button>
          </>
        }
      >
        {remove.error ? <ErrorNotice error={remove.error} /> : <p className="text-sm">“{p.name}” will be deleted for every member.</p>}
      </Dialog>
    </div>
  )
}
