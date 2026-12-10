import { Copy, Link2, Trash2, UserPlus } from 'lucide-react'
import { useState } from 'react'
import { projectsApi } from '../../api/endpoints'
import type { MemberRole, ShareLinkOut } from '../../api/types'
import { useAuth } from '../../auth/context'
import { Button } from '../../components/ui/Button'
import { Card, SectionHeading } from '../../components/ui/Card'
import { SkeletonCard } from '../../components/ui/EmptyState'
import { SelectField, TextField } from '../../components/ui/Field'
import { ErrorNotice, Notice } from '../../components/ui/Notice'
import { formatDate } from '../../lib/format'
import { roleLabel } from '../../lib/labels'
import { useAction, useAsync } from '../../lib/useAsync'
import { sharedViewUrl } from '../../lib/urls'

export function SharingPanel({ projectId, role }: { projectId: string; role: MemberRole }) {
  const { user } = useAuth()
  const isOwner = role === 'owner'
  const canShare = role === 'owner' || role === 'editor'
  const members = useAsync(() => projectsApi.members(projectId), [projectId])
  const links = useAsync(() => (canShare ? projectsApi.shareLinks(projectId) : Promise.resolve([] as ShareLinkOut[])), [projectId, canShare])
  const [email, setEmail] = useState('')
  const [newRole, setNewRole] = useState<MemberRole>('editor')
  const [days, setDays] = useState('7')
  const [created, setCreated] = useState<ShareLinkOut | null>(null)
  const [copied, setCopied] = useState(false)

  const memberAction = useAction(async (fn: () => Promise<unknown>) => {
    await fn()
    await members.reload()
  })
  const linkAction = useAction(async (fn: () => Promise<unknown>) => {
    await fn()
    await links.reload()
  })

  const createdUrl = created?.token ? sharedViewUrl(created.token) : null

  return (
    <div className="grid gap-10 lg:grid-cols-2">
      <section className="flex flex-col gap-4">
        <SectionHeading eyebrow="Collaborate" title="Members" description="Editors can review findings. Viewers can read the project and export the brief." />
        {user?.is_demo && isOwner ? <Notice tone="warning">Guest workspaces can add members, but the people you add need their own BriefReady account first.</Notice> : null}
        {memberAction.error ? <ErrorNotice error={memberAction.error} title="Member update failed" /> : null}
        {members.loading && !members.data ? (
          <SkeletonCard />
        ) : members.error ? (
          <ErrorNotice error={members.error} onRetry={() => void members.reload()} />
        ) : (
          <ul className="card-flat divide-y-[1.5px] divide-hairline">
            {(members.data ?? []).map((m) => (
              <li key={m.user_id} className="flex flex-wrap items-center gap-3 px-4 py-3">
                <div className="min-w-0 flex-1">
                  <p className="truncate font-semibold">{m.display_name}{m.user_id === user?.id ? ' (you)' : ''}</p>
                  <p className="truncate text-xs text-muted">{m.email}</p>
                </div>
                {isOwner && m.role !== 'owner' ? (
                  <>
                    <label className="sr-only" htmlFor={`role-${m.user_id}`}>Role for {m.display_name}</label>
                    <select id={`role-${m.user_id}`} className="field min-h-9 w-auto py-1 text-sm" value={m.role} onChange={(e) => void memberAction.run(() => projectsApi.updateMember(projectId, m.user_id, e.target.value as MemberRole))}>
                      <option value="editor">Editor</option>
                      <option value="viewer">Viewer</option>
                    </select>
                    <button type="button" aria-label={`Remove ${m.display_name}`} className="grid size-9 place-items-center rounded-full hover:bg-ivory" onClick={() => void memberAction.run(() => projectsApi.removeMember(projectId, m.user_id))}>
                      <Trash2 size={15} aria-hidden="true" />
                    </button>
                  </>
                ) : (
                  <span className="rounded-full border-[1.5px] border-line px-2.5 py-0.5 text-xs font-semibold">{roleLabel[m.role]}</span>
                )}
              </li>
            ))}
          </ul>
        )}
        {isOwner ? (
          <Card flat className="p-4">
            <form
              className="flex flex-col gap-3 sm:flex-row sm:items-end"
              onSubmit={(e) => {
                e.preventDefault()
                void memberAction.run(() => projectsApi.addMember(projectId, email.trim(), newRole)).then(() => setEmail(''))
              }}
            >
              <TextField wrapClassName="flex-1" type="email" label="Add by email" value={email} onChange={(e) => setEmail(e.target.value)} required placeholder="teammate@studio.com" />
              <SelectField label="Role" value={newRole} onChange={(e) => setNewRole(e.target.value as MemberRole)}>
                <option value="editor">Editor</option>
                <option value="viewer">Viewer</option>
              </SelectField>
              <Button type="submit" variant="secondary" loading={memberAction.pending} icon={<UserPlus size={16} aria-hidden="true" />}>
                Add
              </Button>
            </form>
          </Card>
        ) : null}
      </section>

      <section className="flex flex-col gap-4">
        <SectionHeading eyebrow="Send to the client" title="Read-only share links" description="Anyone with the link can view the conversation, findings and brief. They can’t edit anything." />
        {!canShare ? (
          <Notice>Only owners and editors can create share links.</Notice>
        ) : (
          <>
            <Card flat className="p-4">
              <form
                className="flex flex-col gap-3 sm:flex-row sm:items-end"
                onSubmit={(e) => {
                  e.preventDefault()
                  setCopied(false)
                  void linkAction.run(async () => setCreated(await projectsApi.createShareLink(projectId, days ? Number(days) : null)))
                }}
              >
                <SelectField wrapClassName="flex-1" label="Link expires" value={days} onChange={(e) => setDays(e.target.value)}>
                  <option value="1">In 1 day</option>
                  <option value="7">In 7 days</option>
                  <option value="30">In 30 days</option>
                  <option value="">Never</option>
                </SelectField>
                <Button type="submit" loading={linkAction.pending} icon={<Link2 size={16} aria-hidden="true" />}>
                  Create link
                </Button>
              </form>
            </Card>
            {linkAction.error ? <ErrorNotice error={linkAction.error} title="Share link failed" /> : null}
            {createdUrl ? (
              <Notice tone="success" title="Link created. Copy it now; it won’t be shown again.">
                <div className="mt-2 flex flex-col gap-2 sm:flex-row">
                  <input readOnly value={createdUrl} className="field min-h-10 flex-1 font-mono text-xs" onFocus={(e) => e.currentTarget.select()} aria-label="Share link URL" />
                  <Button
                    size="sm"
                    variant="secondary"
                    icon={<Copy size={15} aria-hidden="true" />}
                    onClick={() => {
                      void navigator.clipboard.writeText(createdUrl).then(() => setCopied(true), () => setCopied(false))
                    }}
                  >
                    {copied ? 'Copied' : 'Copy'}
                  </Button>
                </div>
              </Notice>
            ) : null}
            {links.loading && !links.data ? (
              <SkeletonCard lines={2} />
            ) : links.error ? (
              <ErrorNotice error={links.error} onRetry={() => void links.reload()} />
            ) : (links.data ?? []).length === 0 ? (
              <p className="text-sm text-muted">No share links yet.</p>
            ) : (
              <ul className="card-flat divide-y-[1.5px] divide-hairline">
                {(links.data ?? []).map((l) => (
                  <li key={l.id} className="flex items-center gap-3 px-4 py-3 text-sm">
                    <span className="font-mono">{l.token_prefix}…</span>
                    <span className="flex-1 text-xs text-muted">
                      {l.revoked ? 'Revoked' : l.expires_at ? `Expires ${formatDate(l.expires_at)}` : 'No expiry'} · opened {l.access_count}×
                    </span>
                    {!l.revoked ? (
                      <Button size="sm" variant="danger" onClick={() => void linkAction.run(() => projectsApi.revokeShareLink(projectId, l.id))}>
                        Revoke
                      </Button>
                    ) : null}
                  </li>
                ))}
              </ul>
            )}
          </>
        )}
      </section>
    </div>
  )
}
