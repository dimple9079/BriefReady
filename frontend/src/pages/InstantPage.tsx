import { safeFilename } from '../lib/format'
import { ArrowRight, Download, FileText, Pencil, RotateCcw, Trash2 } from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { coreApi } from '../api/endpoints'
import { saveFile } from '../api/client'
import { toApiError, type ApiError } from '../api/errors'
import type { AnalyzeResponse, BriefResponse, Language, ProjectType, Question, Tone } from '../api/types'
import { useAuth } from '../auth/context'
import { BriefDocument } from '../components/analysis/BriefDocument'
import { ConversationComposer, draftIsEmpty, draftToPayload, emptyDraft, type ConversationDraft } from '../components/analysis/ConversationComposer'
import { CoverageMeter } from '../components/analysis/CoverageMeter'
import { FindingsBoard } from '../components/analysis/FindingsBoard'
import { MessageThread } from '../components/analysis/MessageThread'
import { ModeBadge, modeExplanation } from '../components/analysis/ModeBadge'
import { QuestionsList } from '../components/analysis/QuestionsList'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { CopyButton } from '../components/ui/CopyButton'
import { SkeletonCard } from '../components/ui/EmptyState'
import { SelectField, TextField } from '../components/ui/Field'
import { ErrorNotice, Notice } from '../components/ui/Notice'
import { Segmented } from '../components/ui/Segmented'
import { LANGUAGES, PROJECT_TYPES, languageLabel, projectTypeLabel, toneLabel } from '../lib/labels'
import { saveConversationAsProject } from '../lib/saveToWorkspace'
import { useAsync } from '../lib/useAsync'
import { useHealth } from '../lib/useHealth'
import { clearInstant, loadInstant, saveInstant, type InstantSettings } from '../lib/instantDraft'

type Tab = 'findings' | 'questions' | 'brief'

type Settings = InstantSettings

const DEFAULT_SETTINGS: Settings = { name: '', projectType: 'website', language: 'auto', tone: 'formal', useLlm: false }

/**
 * In-memory cache so leaving and returning to the page keeps the last analysis. The input draft and settings are
 * also autosaved to this browser's localStorage (never to the server) and restored on the next visit; the
 * analysis result is kept in memory only. "Clear data" wipes both.
 */
const stored = typeof window === 'undefined' ? null : loadInstant(DEFAULT_SETTINGS)
const memo: { draft: ConversationDraft; settings: Settings; result: AnalyzeResponse | null; restored: boolean } = {
  draft: stored?.draft ?? emptyDraft(),
  settings: stored?.settings ?? DEFAULT_SETTINGS,
  result: null,
  restored: !!stored && !draftIsEmpty(stored.draft),
}

function questionText(q: Question, tone: Tone): Question {
  return { ...q, text: tone === 'formal' ? q.text_formal : q.text_short }
}

export function InstantPage() {
  const navigate = useNavigate()
  const { session, startGuest } = useAuth()
  const health = useHealth()
  const samples = useAsync(() => coreApi.samples(), [])

  const [draft, setDraft] = useState<ConversationDraft>(memo.draft)
  const [composerKey, setComposerKey] = useState(0)
  const [settings, setSettings] = useState<Settings>(memo.settings)
  const [result, setResult] = useState<AnalyzeResponse | null>(memo.result)
  const [analyzing, setAnalyzing] = useState(false)
  const [error, setError] = useState<ApiError | null>(null)
  const [tab, setTab] = useState<Tab>('findings')
  const [activeEvidence, setActiveEvidence] = useState<string | null>(null)
  const [brief, setBrief] = useState<BriefResponse | null>(null)
  const [briefTone, setBriefTone] = useState<Tone>(memo.settings.tone)
  const [briefBusy, setBriefBusy] = useState<'brief' | 'md' | 'pdf' | null>(null)
  const [briefError, setBriefError] = useState<ApiError | null>(null)
  const [saving, setSaving] = useState(false)
  const [saveError, setSaveError] = useState<ApiError | null>(null)
  const [restored, setRestored] = useState(memo.restored)
  const [autosave, setAutosave] = useState<'on' | 'off'>('on')
  // Synchronous guards so a double click / double Enter can never start two requests before React re-renders.
  const analyzeInFlight = useRef(false)
  const saveInFlight = useRef(false)

  // Debounced autosave of the input (draft + settings) to localStorage.
  useEffect(() => {
    const t = window.setTimeout(() => {
      if (draftIsEmpty(draft) && !settings.name) {
        clearInstant()
        return
      }
      setAutosave(saveInstant(draft, settings) ? 'on' : 'off')
    }, 400)
    return () => window.clearTimeout(t)
  }, [draft, settings])

  const llmAvailable = health.data?.llm_configured ?? false
  const updateDraft = (d: ConversationDraft) => {
    memo.draft = d
    setDraft(d)
  }
  const updateSettings = (patch: Partial<Settings>) => {
    setSettings((s) => {
      const next = { ...s, ...patch }
      memo.settings = next
      return next
    })
  }

  const loadSample = (id: string) => {
    const s = samples.data?.items.find((x) => x.id === id)
    if (!s) return
    const d: ConversationDraft = s.conversation.messages?.length
      ? { mode: 'messages', messages: s.conversation.messages }
      : { mode: 'paste', rawText: s.conversation.raw_text ?? '' }
    updateDraft(d)
    setComposerKey((k) => k + 1)
    updateSettings({ name: s.title, projectType: s.project_type, language: s.language, tone: s.tone })
  }

  const analyze = async () => {
    if (analyzeInFlight.current || draftIsEmpty(draft)) return
    analyzeInFlight.current = true
    setAnalyzing(true)
    setError(null)
    setBrief(null)
    try {
      const r = await coreApi.analyze({
        conversation: draftToPayload(draft),
        project_type: settings.projectType,
        language: settings.language,
        tone: settings.tone,
        use_llm: llmAvailable && settings.useLlm,
        project_name: settings.name.trim() || null,
      })
      memo.result = r
      setResult(r)
      setBriefTone(settings.tone)
      setTab('findings')
      window.scrollTo({ top: 0, behavior: 'smooth' })
    } catch (e) {
      setError(await toApiError(e))
    } finally {
      analyzeInFlight.current = false
      setAnalyzing(false)
    }
  }

  const reset = () => {
    memo.result = null
    setResult(null)
    setBrief(null)
    setActiveEvidence(null)
  }

  /** Clear data: forget the draft, settings and result in memory and in this browser's storage. */
  const clearData = () => {
    if (!window.confirm('Clear the conversation, settings and results from this browser? This cannot be undone.')) return
    clearInstant()
    memo.draft = emptyDraft()
    memo.settings = DEFAULT_SETTINGS
    memo.result = null
    memo.restored = false
    setDraft(memo.draft)
    setSettings(DEFAULT_SETTINGS)
    setBriefTone(DEFAULT_SETTINGS.tone)
    setComposerKey((k) => k + 1)
    setResult(null)
    setBrief(null)
    setError(null)
    setActiveEvidence(null)
    setRestored(false)
  }

  const generateBrief = useCallback(
    async (tone: Tone) => {
      if (!result) return
      setBriefBusy('brief')
      setBriefError(null)
      try {
        setBrief(await coreApi.brief(result, tone))
      } catch (e) {
        setBriefError(await toApiError(e))
      } finally {
        setBriefBusy(null)
      }
    },
    [result],
  )

  const exportFile = async (kind: 'md' | 'pdf') => {
    if (!result) return
    setBriefBusy(kind)
    setBriefError(null)
    try {
      const name = safeFilename(result.project_name)
      saveFile(kind === 'md' ? await coreApi.exportMarkdown(result, briefTone, name) : await coreApi.exportPdf(result, briefTone, name))
    } catch (e) {
      setBriefError(await toApiError(e))
    } finally {
      setBriefBusy(null)
    }
  }

  const reviewInWorkspace = async () => {
    if (!result || saveInFlight.current) return
    saveInFlight.current = true
    setSaving(true)
    setSaveError(null)
    try {
      if (!session) await startGuest()
      const p = await saveConversationAsProject({
        name: settings.name.trim() || result.project_name || 'Untitled project',
        projectType: settings.projectType,
        language: settings.language,
        tone: settings.tone,
        conversation: draftToPayload(draft),
        useLlm: llmAvailable && settings.useLlm,
      })
      navigate(`/projects/${p.id}`)
    } catch (e) {
      setSaveError(await toApiError(e))
    } finally {
      saveInFlight.current = false
      setSaving(false)
    }
  }

  const questions = useMemo(() => (result ? result.questions.map((q) => questionText(q, briefTone)) : []), [result, briefTone])

  if (!result) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 sm:py-14">
        <div className="mb-10 max-w-3xl">
          <p className="eyebrow mb-3 flex items-center gap-2 text-ink">
            <span className="size-2 rounded-full bg-accent" aria-hidden="true" /> Instant analysis · no account needed
          </p>
          <h1 className="text-4xl leading-[1.02] font-bold sm:text-6xl">
            Paste the chat. <span className="accent-serif">See what’s real.</span>
          </h1>
          <p className="mt-4 max-w-2xl text-lg text-muted">
            BriefReady reads the client’s messages and sorts every requirement into confirmed, unclear, missing or conflicting, each tied to the exact words the client used.
          </p>
        </div>

        <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_22rem]">
          <Card className="p-5 sm:p-7">
            <form
              onSubmit={(e) => {
                e.preventDefault()
                void analyze()
              }}
              className="flex flex-col gap-5"
            >
              {restored ? (
                <Notice>Restored your last draft from this browser. Use “Clear data” to remove it.</Notice>
              ) : null}
              <ConversationComposer key={composerKey} draft={draft} onChange={updateDraft} disabled={analyzing} />
              {error ? <ErrorNotice error={error} title="Analysis failed" /> : null}
              <div className="flex flex-wrap items-center gap-3">
                <Button type="submit" size="lg" loading={analyzing} disabled={draftIsEmpty(draft)} icon={analyzing ? undefined : <ArrowRight size={18} aria-hidden="true" />}>
                  {analyzing ? 'Analysing…' : 'Analyse conversation'}
                </Button>
                <Button type="button" variant="ghost" onClick={clearData} disabled={analyzing || (draftIsEmpty(draft) && !settings.name && !restored)} icon={<Trash2 size={16} aria-hidden="true" />}>
                  Clear data
                </Button>
                <p className="text-sm text-muted">
                  {llmAvailable && settings.useLlm ? 'The AI step is on: message text is sent to the configured AI provider.' : 'Rules-only: your text is not sent to any AI provider.'}
                </p>
                <p className="w-full text-xs text-muted">
                  {autosave === 'on' ? 'Your draft is autosaved in this browser only, not on the server.' : 'Autosave is unavailable in this browser (storage is blocked or full).'}
                </p>
              </div>
            </form>
          </Card>

          <aside className="flex flex-col gap-6">
            <Card flat className="flex flex-col gap-4 p-5">
              <h2 className="text-lg font-bold">Project context</h2>
              <TextField label="Project name (optional)" value={settings.name} onChange={(e) => updateSettings({ name: e.target.value })} placeholder="Bakery website" maxLength={200} />
              <SelectField label="Project type" value={settings.projectType} onChange={(e) => updateSettings({ projectType: e.target.value as ProjectType })} hint="Decides which decisions are expected, so the analysis can flag what’s missing.">
                {PROJECT_TYPES.map((t) => <option key={t} value={t}>{projectTypeLabel[t]}</option>)}
              </SelectField>
              <SelectField label="Language" value={settings.language} onChange={(e) => updateSettings({ language: e.target.value as Language })}>
                {LANGUAGES.map((l) => <option key={l} value={l}>{languageLabel[l]}</option>)}
              </SelectField>
              <div className="flex flex-col gap-1.5">
                <span className="text-sm font-semibold">Question tone</span>
                <Segmented<Tone> label="Question tone" size="sm" value={settings.tone} onChange={(t) => updateSettings({ tone: t })} options={[{ value: 'formal', label: toneLabel.formal }, { value: 'short', label: toneLabel.short }]} />
              </div>
              {llmAvailable ? (
                <label className="flex items-start gap-3 rounded-xl border-[1.5px] border-hairline p-3 text-sm">
                  <input type="checkbox" checked={settings.useLlm} onChange={(e) => updateSettings({ useLlm: e.target.checked })} className="mt-0.5 size-4 accent-[var(--color-accent)]" />
                  <span>
                    <span className="font-semibold">Use the AI step</span>
                    <span className="block text-muted">Sends the conversation to the AI provider configured on this server. Every suggestion is still verified against your text.</span>
                  </span>
                </label>
              ) : health.data ? (
                <p className="text-xs text-muted">This server runs rules-only. Nothing you paste is sent to an AI provider.</p>
              ) : null}
            </Card>

            <section aria-labelledby="samples-h" className="flex flex-col gap-3">
              <h2 id="samples-h" className="eyebrow text-muted">Or start from a sample</h2>
              {samples.loading ? (
                <SkeletonCard lines={2} />
              ) : samples.error ? (
                <ErrorNotice error={samples.error} title="Samples unavailable" onRetry={() => void samples.reload()} />
              ) : (
                <ul className="flex flex-col gap-2">
                  {samples.data?.items.map((s) => (
                    <li key={s.id}>
                      <button
                        type="button"
                        onClick={() => loadSample(s.id)}
                        className="group w-full rounded-2xl border-[1.5px] border-line bg-surface px-4 py-3 text-left transition-shadow hover:shadow-offset-sm"
                      >
                        <span className="flex items-center justify-between gap-2 font-semibold">
                          {s.title}
                          <ArrowRight size={16} aria-hidden="true" className="shrink-0 transition-transform group-hover:translate-x-0.5" />
                        </span>
                        <span className="mt-0.5 block text-sm text-muted">{s.description}</span>
                        <span className="mt-1 block text-xs text-muted">{projectTypeLabel[s.project_type]} · {languageLabel[s.language]}</span>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </aside>
        </div>
      </div>
    )
  }

  return (
    <div>
      <section data-band className="bg-ink text-on-dark">
        <div className="mx-auto grid max-w-7xl gap-8 px-4 py-10 sm:px-6 lg:grid-cols-[minmax(0,1fr)_26rem] lg:items-end">
          <div>
            <p className="eyebrow mb-3 text-accent">Analysis complete</p>
            <h1 className="text-3xl leading-tight font-bold sm:text-5xl">{result.project_name ?? 'Your conversation'}</h1>
            <p className="mt-3 max-w-xl text-on-dark-muted">
              {result.messages.length} message{result.messages.length === 1 ? '' : 's'} · {result.findings.length} findings · {projectTypeLabel[result.project_type]} · language detected: {result.language_detected}
            </p>
            <div className="mt-5 flex flex-wrap items-center gap-3">
              <ModeBadge mode={result.analysis_mode} llm={result.llm} />
              <span className="text-xs text-on-dark-muted">{modeExplanation(result.analysis_mode, result.llm)}</span>
            </div>
            {result.warnings && result.warnings.length > 0 ? (
              <ul className="mt-4 flex flex-col gap-1 text-sm text-on-dark-muted">
                {result.warnings.map((w) => <li key={w}>⚠ {w}</li>)}
              </ul>
            ) : null}
          </div>
          <div className="rounded-[var(--radius-panel)] border-2 border-on-dark-muted p-5">
            <CoverageMeter coverage={result.coverage} dark />
          </div>
        </div>
      </section>

      <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
        <div className="mb-6 flex flex-col gap-4 rounded-[var(--radius-card)] border-2 border-line bg-accent-soft p-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="text-sm">
            <p className="font-semibold">Want to accept, edit, reject or add findings?</p>
            <p className="text-ink/80">
              Review decisions are saved on the server, so they happen in a project. {session ? 'This saves the conversation to your workspace.' : 'You get a passwordless guest workspace (valid for 3 hours). No sign-up needed.'}
            </p>
            {saveError ? <ErrorNotice error={saveError} title="Could not open the workspace" className="mt-2" /> : null}
          </div>
          <div className="flex shrink-0 flex-wrap gap-2">
            <Button variant="ghost" onClick={clearData} icon={<Trash2 size={16} aria-hidden="true" />}>
              Clear data
            </Button>
            <Button variant="secondary" onClick={reset} icon={<RotateCcw size={16} aria-hidden="true" />}>
              Edit input
            </Button>
            <Button onClick={() => void reviewInWorkspace()} loading={saving} icon={<Pencil size={16} aria-hidden="true" />}>
              Review in workspace
            </Button>
          </div>
        </div>

        <div className="grid gap-8 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
          <section aria-labelledby="conv-h" className="lg:sticky lg:top-24 lg:max-h-[calc(100dvh-7rem)] lg:overflow-y-auto lg:pr-1">
            <h2 id="conv-h" className="eyebrow mb-3 text-muted">Conversation · highlighted quotes are evidence</h2>
            <MessageThread messages={result.messages} evidence={result.evidence} activeEvidenceId={activeEvidence} onSelectEvidence={setActiveEvidence} />
          </section>

          <section aria-label="Results" className="flex min-w-0 flex-col gap-5">
            <Segmented<Tab>
              label="Result view"
              value={tab}
              onChange={(t) => {
                setTab(t)
                if (t === 'brief' && !brief) void generateBrief(briefTone)
              }}
              options={[
                { value: 'findings', label: 'Findings', count: result.findings.length },
                { value: 'questions', label: 'Client questions', count: result.questions.length },
                { value: 'brief', label: 'Brief & export' },
              ]}
            />
            {tab === 'findings' ? (
              <FindingsBoard findings={result.findings} evidence={result.evidence} activeEvidenceId={activeEvidence} onSelectEvidence={setActiveEvidence} />
            ) : null}
            {tab === 'questions' ? (
              <div className="flex flex-col gap-4">
                <Segmented<Tone> label="Question tone" size="sm" value={briefTone} onChange={setBriefTone} options={[{ value: 'formal', label: toneLabel.formal }, { value: 'short', label: toneLabel.short }]} />
                <QuestionsList questions={questions} />
              </div>
            ) : null}
            {tab === 'brief' ? (
              <div className="flex flex-col gap-4">
                <div className="flex flex-wrap items-center gap-3">
                  <Segmented<Tone>
                    label="Brief tone"
                    size="sm"
                    value={briefTone}
                    onChange={(t) => {
                      setBriefTone(t)
                      void generateBrief(t)
                    }}
                    options={[{ value: 'formal', label: toneLabel.formal }, { value: 'short', label: toneLabel.short }]}
                  />
                  <div className="ml-auto flex flex-wrap gap-2">
                    <CopyButton text={brief?.markdown} label="Copy brief" disabled={briefBusy !== null} />
                    <Button variant="secondary" size="sm" loading={briefBusy === 'md'} disabled={briefBusy !== null} onClick={() => void exportFile('md')} icon={<FileText size={16} aria-hidden="true" />}>
                      Markdown
                    </Button>
                    <Button variant="dark" size="sm" loading={briefBusy === 'pdf'} disabled={briefBusy !== null} onClick={() => void exportFile('pdf')} icon={<Download size={16} aria-hidden="true" />}>
                      PDF
                    </Button>
                  </div>
                </div>
                <Notice>
                  This brief comes from the unreviewed analysis, so it contains only what the client stated explicitly. Review the findings in a workspace to confirm more.
                </Notice>
                {briefError ? <ErrorNotice error={briefError} title="Brief unavailable" onRetry={() => void generateBrief(briefTone)} /> : null}
                {briefBusy === 'brief' && !brief ? <SkeletonCard lines={6} /> : brief ? <BriefDocument brief={brief.brief} /> : null}
              </div>
            ) : null}
          </section>
        </div>
      </div>
    </div>
  )
}
