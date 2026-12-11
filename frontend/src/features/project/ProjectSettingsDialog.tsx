import { useState, type FormEvent } from 'react'
import { projectsApi } from '../../api/endpoints'
import type { Language, ProjectOut, ProjectType, Tone } from '../../api/types'
import { Button } from '../../components/ui/Button'
import { Dialog } from '../../components/ui/Dialog'
import { SelectField, TextArea, TextField } from '../../components/ui/Field'
import { ErrorNotice } from '../../components/ui/Notice'
import { LANGUAGES, PROJECT_TYPES, languageLabel, projectTypeLabel, toneLabel } from '../../lib/labels'
import { useAction } from '../../lib/useAsync'

/** PATCH /projects/{id} for editors+, and POST /projects/{id}/reset for owners. */
export function ProjectSettingsDialog({ project, open, onClose, onSaved }: { project: ProjectOut; open: boolean; onClose: () => void; onSaved: () => void }) {
  const [name, setName] = useState(project.name)
  const [description, setDescription] = useState(project.description ?? '')
  const [projectType, setProjectType] = useState<ProjectType>(project.project_type)
  const [language, setLanguage] = useState<Language>(project.language)
  const [tone, setTone] = useState<Tone>(project.tone)
  const [confirmReset, setConfirmReset] = useState(false)

  const save = useAction(async () => {
    await projectsApi.update(project.id, { name: name.trim(), description: description.trim() || null, project_type: projectType, language, tone })
    onSaved()
    onClose()
  }, { exclusive: true })
  const reset = useAction(async () => {
    await projectsApi.reset(project.id)
    setConfirmReset(false)
    onSaved()
    onClose()
  }, { exclusive: true })

  const submit = (e: FormEvent) => {
    e.preventDefault()
    void save.run()
  }

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title="Project settings"
      description="Changing the project type or language takes effect the next time you analyse the conversation."
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>Cancel</Button>
          <Button type="submit" form="project-settings" loading={save.pending} disabled={!name.trim()}>Save changes</Button>
        </>
      }
    >
      <form id="project-settings" onSubmit={submit} className="flex flex-col gap-4">
        <TextField label="Name" value={name} onChange={(e) => setName(e.target.value)} required maxLength={200} />
        <TextArea label="Description (optional)" rows={2} value={description} onChange={(e) => setDescription(e.target.value)} maxLength={2000} />
        <div className="grid gap-4 sm:grid-cols-3">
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
        {save.error ? <ErrorNotice error={save.error} title="Could not save" /> : null}
      </form>

      {project.role === 'owner' ? (
        <div className="mt-6 flex flex-col gap-3 border-t-[1.5px] border-dashed border-line pt-5">
          <div>
            <h3 className="font-bold">Start over</h3>
            <p className="text-sm text-muted">Clears the conversation, analysis, reviews and checklist. Saved versions and share links are kept.</p>
          </div>
          {confirmReset ? (
            <div className="flex flex-wrap gap-2">
              <Button variant="danger" size="sm" loading={reset.pending} onClick={() => void reset.run()}>Yes, clear this project</Button>
              <Button variant="ghost" size="sm" onClick={() => setConfirmReset(false)}>Keep it</Button>
            </div>
          ) : (
            <Button variant="secondary" size="sm" className="self-start" onClick={() => setConfirmReset(true)}>Reset project…</Button>
          )}
          {reset.error ? <ErrorNotice error={reset.error} title="Reset failed" /> : null}
        </div>
      ) : null}
    </Dialog>
  )
}
