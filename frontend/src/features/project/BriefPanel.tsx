import { Download, FileText, RefreshCw } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { saveFile } from '../../api/client'
import { projectsApi } from '../../api/endpoints'
import { toApiError, type ApiError } from '../../api/errors'
import type { BriefResponse, Tone } from '../../api/types'
import { BriefDocument } from '../../components/analysis/BriefDocument'
import { Button } from '../../components/ui/Button'
import { CopyButton } from '../../components/ui/CopyButton'
import { SkeletonCard } from '../../components/ui/EmptyState'
import { ErrorNotice } from '../../components/ui/Notice'
import { Segmented } from '../../components/ui/Segmented'
import { toneLabel } from '../../lib/labels'

export function BriefPanel({ projectId, defaultTone }: { projectId: string; defaultTone: Tone }) {
  const [tone, setTone] = useState<Tone>(defaultTone)
  const [brief, setBrief] = useState<BriefResponse | null>(null)
  const [busy, setBusy] = useState<'brief' | 'md' | 'pdf' | null>(null)
  const [error, setError] = useState<ApiError | null>(null)

  const load = useCallback(
    async (t: Tone) => {
      setBusy('brief')
      setError(null)
      try {
        setBrief(await projectsApi.brief(projectId, t))
      } catch (e) {
        setError(await toApiError(e))
      } finally {
        setBusy(null)
      }
    },
    [projectId],
  )
  useEffect(() => {
    void load(defaultTone)
  }, [load, defaultTone])

  const exportFile = async (kind: 'md' | 'pdf') => {
    setBusy(kind)
    setError(null)
    try {
      saveFile(kind === 'md' ? await projectsApi.exportMarkdown(projectId, tone) : await projectsApi.exportPdf(projectId, tone))
    } catch (e) {
      setError(await toApiError(e))
    } finally {
      setBusy(null)
    }
  }

  return (
    <div className="mx-auto flex max-w-4xl flex-col gap-4">
      <div className="flex flex-wrap items-center gap-3">
        <Segmented<Tone> label="Brief tone" size="sm" value={tone} onChange={(t) => { setTone(t); void load(t) }} options={[{ value: 'formal', label: toneLabel.formal }, { value: 'short', label: toneLabel.short }]} />
        <Button variant="ghost" size="sm" onClick={() => void load(tone)} disabled={busy !== null} icon={<RefreshCw size={15} aria-hidden="true" />}>
          Regenerate
        </Button>
        <div className="ml-auto flex flex-wrap gap-2">
          <CopyButton text={brief?.markdown} label="Copy brief" disabled={busy !== null} />
          <Button variant="secondary" size="sm" loading={busy === 'md'} disabled={busy !== null} onClick={() => void exportFile('md')} icon={<FileText size={16} aria-hidden="true" />}>
            Markdown
          </Button>
          <Button variant="dark" size="sm" loading={busy === 'pdf'} disabled={busy !== null} onClick={() => void exportFile('pdf')} icon={<Download size={16} aria-hidden="true" />}>
            PDF
          </Button>
        </div>
      </div>
      {error ? <ErrorNotice error={error} title="Brief unavailable" onRetry={() => void load(tone)} /> : null}
      {busy === 'brief' && !brief ? <SkeletonCard lines={8} /> : brief ? <BriefDocument brief={brief.brief} /> : null}
    </div>
  )
}
