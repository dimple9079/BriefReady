import { describe, expect, it } from 'vitest'
import { draftIsEmpty, draftToPayload, emptyDraft } from '../components/analysis/ConversationComposer'

describe('draftToPayload', () => {
  it('sends pasted text as raw_text', () => {
    expect(draftToPayload({ mode: 'paste', rawText: 'Hi there' })).toEqual({ raw_text: 'Hi there', messages: null })
  })

  it('treats whitespace-only paste as empty', () => {
    expect(draftIsEmpty({ mode: 'paste', rawText: '   \n' })).toBe(true)
    expect(draftIsEmpty(emptyDraft())).toBe(true)
  })

  it('drops blank messages and normalises optional fields', () => {
    const p = draftToPayload({
      mode: 'messages',
      messages: [
        { text: 'Need a website', sender: ' Priya ', timestamp: '' },
        { text: '   ', sender: 'Client' },
      ],
    })
    expect(p).toEqual({ raw_text: null, messages: [{ text: 'Need a website', sender: 'Priya', timestamp: null }] })
  })

  it('returns null messages when all are blank', () => {
    expect(draftToPayload({ mode: 'messages', messages: [{ text: '' }] })).toEqual({ raw_text: null, messages: null })
  })
})

import { safeFilename } from '../lib/format'

describe('safeFilename', () => {
  it('matches the backend filename pattern', () => {
    const f = safeFilename('Bakery website (WhatsApp, Hinglish, with conflicts)')
    expect(f).toMatch(/^[A-Za-z0-9 _\-.]+$/)
    expect(f).toBe('Bakery website WhatsApp Hinglish with conflicts')
  })
  it('falls back when nothing usable remains', () => {
    expect(safeFilename('₹₹₹')).toBe('briefready-brief')
    expect(safeFilename(null)).toBe('briefready-brief')
  })
})
