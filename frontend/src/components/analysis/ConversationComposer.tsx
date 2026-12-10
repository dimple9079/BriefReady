import { Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'
import type { MessageInput } from '../../api/types'
import { Button } from '../ui/Button'
import { TextArea, TextField } from '../ui/Field'
import { Segmented } from '../ui/Segmented'

export type ConversationDraft = { mode: 'paste'; rawText: string } | { mode: 'messages'; messages: MessageInput[] }

export function emptyDraft(): ConversationDraft {
  return { mode: 'paste', rawText: '' }
}

/** Request payload for ConversationInput / ProjectCreate. Empty messages are dropped; the backend parses everything else. */
export function draftToPayload(d: ConversationDraft): { raw_text: string | null; messages: MessageInput[] | null } {
  if (d.mode === 'paste') return { raw_text: d.rawText.trim() ? d.rawText : null, messages: null }
  const messages = d.messages.filter((m) => m.text.trim()).map((m) => ({ ...m, sender: m.sender?.trim() || null, timestamp: m.timestamp?.trim() || null }))
  return { raw_text: null, messages: messages.length ? messages : null }
}

export function draftIsEmpty(d: ConversationDraft): boolean {
  const p = draftToPayload(d)
  return !p.raw_text && !p.messages
}

export function ConversationComposer({ draft, onChange, disabled, messagesOnly = false }: { draft: ConversationDraft; onChange: (d: ConversationDraft) => void; disabled?: boolean; messagesOnly?: boolean }) {
  const [msgs, setMsgs] = useState<MessageInput[]>(draft.mode === 'messages' ? draft.messages : [{ text: '', sender: 'Client' }])

  const updateMsgs = (next: MessageInput[]) => {
    setMsgs(next)
    onChange({ mode: 'messages', messages: next })
  }

  return (
    <div className="flex flex-col gap-4">
      {messagesOnly ? null : <Segmented<'paste' | 'messages'>
        label="Input format"
        value={draft.mode}
        onChange={(m) => onChange(m === 'paste' ? { mode: 'paste', rawText: draft.mode === 'paste' ? draft.rawText : '' } : { mode: 'messages', messages: msgs })}
        options={[
          { value: 'paste', label: 'Paste a chat or email' },
          { value: 'messages', label: 'Add messages one by one' },
        ]}
      />}
      {draft.mode === 'paste' ? (
        <TextArea
          label="Client conversation"
          rows={12}
          value={draft.rawText}
          disabled={disabled}
          onChange={(e) => onChange({ mode: 'paste', rawText: e.target.value })}
          placeholder={'Paste a WhatsApp export, an email thread, numbered messages or “Name: text” lines.\n\n[12/03/24, 10:14] Priya: Hi! We need a website for the bakery…'}
          hint="WhatsApp exports (iOS and Android), email threads, numbered messages and “Name: text” lines are split into messages automatically. English and Hinglish are supported."
          className="min-h-64 font-[450]"
        />
      ) : (
        <div className="flex flex-col gap-3">
          {msgs.map((m, i) => (
            <fieldset key={i} className="card-flat flex flex-col gap-3 p-4">
              <legend className="sr-only">Message {i + 1}</legend>
              <div className="flex items-end gap-3">
                <TextField
                  wrapClassName="flex-1"
                  label={`Message ${i + 1} · sender`}
                  value={m.sender ?? ''}
                  disabled={disabled}
                  onChange={(e) => updateMsgs(msgs.map((x, j) => (j === i ? { ...x, sender: e.target.value } : x)))}
                  placeholder="Client"
                />
                <TextField
                  wrapClassName="flex-1"
                  label="Timestamp (optional)"
                  value={m.timestamp ?? ''}
                  disabled={disabled}
                  onChange={(e) => updateMsgs(msgs.map((x, j) => (j === i ? { ...x, timestamp: e.target.value } : x)))}
                  placeholder="12 Mar, 10:14"
                />
                <Button
                  variant="ghost"
                  size="sm"
                  aria-label={`Remove message ${i + 1}`}
                  disabled={disabled || msgs.length === 1}
                  onClick={() => updateMsgs(msgs.filter((_, j) => j !== i))}
                  icon={<Trash2 size={16} aria-hidden="true" />}
                  className="mb-1"
                />
              </div>
              <TextArea
                label="Text"
                rows={3}
                value={m.text}
                disabled={disabled}
                onChange={(e) => updateMsgs(msgs.map((x, j) => (j === i ? { ...x, text: e.target.value } : x)))}
              />
            </fieldset>
          ))}
          <Button variant="secondary" size="sm" className="self-start" disabled={disabled} onClick={() => updateMsgs([...msgs, { text: '', sender: msgs.at(-1)?.sender ?? 'Client' }])} icon={<Plus size={16} aria-hidden="true" />}>
            Add another message
          </Button>
        </div>
      )}
    </div>
  )
}
