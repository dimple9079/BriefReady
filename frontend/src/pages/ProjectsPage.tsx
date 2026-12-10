import { ArrowUpRight, FolderOpen, Plus } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { projectsApi } from '../api/endpoints'
import type { Language, ProjectType, Tone } from '../api/types'
import { useAuth } from '../auth/context'
import { ConversationComposer, draftToPayload, emptyDraft, type ConversationDraft } from '../components/analysis/ConversationComposer'
import { Button } from '../components/ui/Button'
import { Dialog } from '../components/ui/Dialog'
import { EmptyState, SkeletonCard } from '../components/ui/EmptyState'
import { SelectField, TextArea, TextField } from '../components/ui/Field'
import { ErrorNotice, Notice } from '../components/ui/Notice'
import { formatDate, formatPercent } from '../lib/format'
import { LANGUAGES, PROJECT_TYPES, languageLabel, projectTypeLabel, roleLabel, toneLabel } from '../lib/labels'
import { useAction, useAsync } from '../lib/useAsync'

function CreateProjectDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const navigate = useNavigate()
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [projectType, setProjectType] = useState<ProjectType>('website')
  const [language, setLanguage] = useState<Language>('auto')
  const [tone, setTone] = useState<Tone>('formal')
  const [draft, setDraft] = useState<ConversationDraft>(emptyDraft())
  const [analyseNow, setAnalyseNow] = useState(true)

  const create = useAction(async () => {
    const conv = draftToPayload(draft)
    const p = await projectsApi.create({ name: name.trim(), description: description.trim() || null, project_type: projectType, language, tone, raw_text: conv.raw_text, messages: conv.messages })
    const hasMessages = Boolean(conv.raw_text || conv.messages)
    if (analyseNow && hasMessages) await projectsApi.analyze(p.id, { use_llm: false, tone, create_version: true, preserve_review: false })
    navigate(`/projects/${p.id}${analyseNow && hasMessages ? '' : '?tab=conversation'}`)
  }, { exclusive: true })

  const submit = (e: FormEvent) => {
    e.preventDefault()
    void create.run()
  }

  return (
    <Dialog
      open={open}
      onClose={onClose}
      wide
      title="New project"
      description="Name it, set the context, and paste the client conversation now or later."
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>Cancel</Button>
          <Button type="submit" form="create-project" loading={create.pending} disabled={!name.trim()}>
            Create project
          </Button>
        </>
      }
    >
      <form id="create-project" onSubmit={submit} className="flex flex-col gap-5">
        {create.error ? <ErrorNotice error={create.error} title="Could not create the project" /> : null}
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField label="Project name" value={name} onChange={(e) => setName(e.target.value)} required maxLength={200} placeholder="Sharma Bakery website" />
          <SelectField label="Project type" value={projectType} onChange={(e) => setProjectType(e.target.value as ProjectType)}>
            {PROJECT_TYPES.map((t) => <option key={t} value={t}>{projectTypeLabel[t]}</option>)}
          </SelectField>
          <SelectField label="Language" value={language} onChange={(e) => setLanguage(e.target.value as Language)}>
            {LANGUAGES.map((l) => <option key={l} value={l}>{languageLabel[l]}</option>)}
          </SelectField>
          <SelectField label="Default tone" value={tone} onChange={(e) => setTone(e.target.value as Tone)}>
            <option value="formal">{toneLabel.formal}</option>
            <option value="short">{toneLabel.short}</option>
          </SelectField>
        </div>
        <TextArea label="Description (optional)" rows={2} value={description} onChange={(e) => setDescription(e.target.value)} maxLength={2000} />
        <ConversationComposer draft={draft} onChange={setDraft} disabled={create.pending} />
        <label className="flex items-center gap-3 text-sm">
          <input type="checkbox" checked={analyseNow} onChange={(e) => setAnalyseNow(e.target.checked)} className="size-4 accent-[var(--color-accent)]" />
          Analyse straight away (rules-only)
        </label>
      </form>
    </Dialog>
  )
}

export function ProjectsPage() {
  const { user, isGuest } = useAuth()
  const projects = useAsync(() => projectsApi.list(), [])
  const [creating, setCreating] = useState(false)

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 sm:py-14">
      <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="eyebrow mb-2 text-accent-ink">{isGuest ? 'Guest workspace' : `${user?.display_name ?? ''}’s workspace`}</p>
          <h1 className="text-4xl font-bold sm:text-5xl">
            Projects<span className="accent-serif">.</span>
          </h1>
        </div>
        <Button size="lg" onClick={() => setCreating(true)} icon={<Plus size={18} aria-hidden="true" />}>
          New project
        </Button>
      </div>
      {isGuest ? (
        <Notice tone="warning" className="mb-6">
          This guest workspace expires about 3 hours after it was created. <Link to="/register" className="font-semibold underline">Create an account</Link> to keep projects. Guest projects are not transferred.
        </Notice>
      ) : null}
      {projects.loading && !projects.data ? (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          <SkeletonCard />
          <SkeletonCard />
          <SkeletonCard />
        </div>
      ) : projects.error ? (
        <ErrorNotice error={projects.error} title="Could not load projects" onRetry={() => void projects.reload()} />
      ) : (projects.data?.items ?? []).length === 0 ? (
        <EmptyState icon={<FolderOpen size={32} aria-hidden="true" />} title="No projects yet" action={<Button onClick={() => setCreating(true)} icon={<Plus size={16} aria-hidden="true" />}>Create your first project</Button>}>
          A project keeps one client conversation, its analysis, your review decisions and every version of the brief.
        </EmptyState>
      ) : (
        <ul className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {(projects.data?.items ?? []).map((p) => (
            <li key={p.id}>
              <Link to={`/projects/${p.id}`} className="card group flex h-full flex-col gap-4 p-5 transition-transform hover:-translate-x-0.5 hover:-translate-y-0.5 hover:shadow-offset-lg">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="eyebrow text-[0.6875rem] text-accent-ink">{projectTypeLabel[p.project_type]}</p>
                    <h2 className="mt-1 font-sans text-lg leading-snug font-bold tracking-normal break-words">{p.name}</h2>
                  </div>
                  <ArrowUpRight size={20} aria-hidden="true" className="shrink-0 transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5" />
                </div>
                {p.description ? <p className="line-clamp-2 text-sm text-muted">{p.description}</p> : null}
                <div className="mt-auto flex flex-wrap items-end justify-between gap-2 border-t-[1.5px] border-dashed border-line pt-3">
                  <div>
                    {p.has_analysis && p.resolution_percent !== null && p.resolution_percent !== undefined ? (
                      <p className="font-display text-3xl font-bold tabular-nums">
                        {formatPercent(p.resolution_percent)} <span className="font-sans text-xs font-semibold text-muted">resolved</span>
                      </p>
                    ) : (
                      <p className="text-sm font-semibold text-muted">{p.has_analysis ? 'Analysed' : 'Not analysed yet'}</p>
                    )}
                    <p className="text-xs text-muted">{p.message_count} messages · {roleLabel[p.role]}{p.latest_version ? ` · v${p.latest_version}` : ''}</p>
                  </div>
                  <p className="text-xs text-muted">{formatDate(p.updated_at)}</p>
                </div>
              </Link>
            </li>
          ))}
        </ul>
      )}
      {creating ? <CreateProjectDialog open onClose={() => setCreating(false)} /> : null}
    </div>
  )
}
