import type { Language, MessageInput, ProjectType, Tone } from '../api/types'
import type { ConversationDraft } from '../components/analysis/ConversationComposer'
import { LANGUAGES, PROJECT_TYPES } from './labels'

/**
 * Browser-only autosave for the Instant analysis input (Phase 3, D-027).
 * The draft and settings live in this browser's localStorage only — nothing is sent to the server
 * until the user presses Analyse. Every access is guarded: private mode, disabled storage or a full
 * quota simply turn autosave off.
 */
export interface InstantSettings {
  name: string
  projectType: ProjectType
  language: Language
  tone: Tone
  useLlm: boolean
}

export interface StoredInstant {
  draft: ConversationDraft
  settings: InstantSettings
  savedAt: string
}

export const INSTANT_STORAGE_KEY = 'briefready.instant.v1'

function storage(): Storage | null {
  try {
    const s = window.localStorage
    const probe = '__briefready_probe__'
    s.setItem(probe, '1')
    s.removeItem(probe)
    return s
  } catch {
    return null
  }
}

function isDraft(v: unknown): v is ConversationDraft {
  if (!v || typeof v !== 'object') return false
  const d = v as Record<string, unknown>
  if (d.mode === 'paste') return typeof d.rawText === 'string'
  if (d.mode === 'messages')
    return Array.isArray(d.messages) && d.messages.every((m: unknown) => !!m && typeof m === 'object' && typeof (m as MessageInput).text === 'string')
  return false
}

export function loadInstant(defaults: InstantSettings): StoredInstant | null {
  const s = storage()
  if (!s) return null
  try {
    const raw = s.getItem(INSTANT_STORAGE_KEY)
    if (!raw) return null
    const parsed = JSON.parse(raw) as Partial<StoredInstant>
    if (!isDraft(parsed.draft)) return null
    const st = (parsed.settings ?? {}) as Partial<InstantSettings>
    return {
      draft: parsed.draft,
      settings: {
        name: typeof st.name === 'string' ? st.name : defaults.name,
        projectType: PROJECT_TYPES.includes(st.projectType as ProjectType) ? (st.projectType as ProjectType) : defaults.projectType,
        language: LANGUAGES.includes(st.language as Language) ? (st.language as Language) : defaults.language,
        tone: st.tone === 'short' || st.tone === 'formal' ? st.tone : defaults.tone,
        useLlm: typeof st.useLlm === 'boolean' ? st.useLlm : defaults.useLlm,
      },
      savedAt: typeof parsed.savedAt === 'string' ? parsed.savedAt : '',
    }
  } catch {
    return null
  }
}

/** Returns false when storage is unavailable or full. */
export function saveInstant(draft: ConversationDraft, settings: InstantSettings): boolean {
  const s = storage()
  if (!s) return false
  try {
    s.setItem(INSTANT_STORAGE_KEY, JSON.stringify({ draft, settings, savedAt: new Date().toISOString() } satisfies StoredInstant))
    return true
  } catch {
    return false
  }
}

export function clearInstant(): void {
  try {
    window.localStorage.removeItem(INSTANT_STORAGE_KEY)
  } catch {
    // storage unavailable: nothing was stored
  }
}
