/** Display labels for backend enums. Values come from the OpenAPI enums; only the wording is a frontend concern. */
import type { AnalysisMode, FindingStatus, FindingType, Language, MemberRole, Priority, ProjectType, ReviewState, Severity, Tone, WebhookEvent } from '../api/types'

export const STATUS_ORDER: FindingStatus[] = ['confirmed', 'unclear', 'missing', 'conflict']

export const statusLabel: Record<FindingStatus, string> = {
  confirmed: 'Confirmed',
  unclear: 'Unclear',
  missing: 'Missing',
  conflict: 'Conflict',
}

export const statusHint: Record<FindingStatus, string> = {
  confirmed: 'Stated explicitly by the client, with a verbatim quote.',
  unclear: 'Mentioned, but too vague to build from.',
  missing: 'A decision this kind of project needs that nobody has stated.',
  conflict: 'The client said incompatible things in different messages.',
}

export const typeLabel: Record<FindingType, string> = {
  deliverable: 'Deliverable',
  feature: 'Feature',
  constraint: 'Constraint',
  date: 'Date',
  responsibility: 'Responsibility',
  vague_term: 'Vague term',
  missing_decision: 'Missing decision',
  conflict: 'Conflict',
}

export const reviewLabel: Record<ReviewState, string> = {
  pending: 'Pending review',
  accepted: 'Accepted',
  edited: 'Edited',
  rejected: 'Rejected',
  added_by_user: 'Added by you',
}

export const severityLabel: Record<Severity, string> = { high: 'High', medium: 'Medium', low: 'Low' }
export const priorityLabel: Record<Priority, string> = { P1: 'P1 · Blocking', P2: 'P2 · Important', P3: 'P3 · Nice to know' }

export const projectTypeLabel: Record<ProjectType, string> = {
  website: 'Website',
  ecommerce: 'E-commerce store',
  mobile_app: 'Mobile app',
  web_app: 'Web app',
  branding_design: 'Branding & design',
  marketing: 'Marketing',
  other: 'Other',
}
export const PROJECT_TYPES = Object.keys(projectTypeLabel) as ProjectType[]

export const languageLabel: Record<Language, string> = { auto: 'Detect automatically', en: 'English', hinglish: 'Hinglish' }
export const LANGUAGES = Object.keys(languageLabel) as Language[]

export const toneLabel: Record<Tone, string> = { formal: 'Formal · email', short: 'Short · WhatsApp' }

export const modeLabel: Record<AnalysisMode, string> = {
  rules_only: 'Rules-only analysis',
  llm_enhanced: 'AI-assisted analysis',
  rules_fallback: 'Rules fallback (AI unavailable)',
}

export const roleLabel: Record<MemberRole, string> = { owner: 'Owner', editor: 'Editor', viewer: 'Viewer' }

export const WEBHOOK_EVENTS: WebhookEvent[] = [
  'analysis.completed',
  'finding.reviewed',
  'conflict.resolved',
  'brief.generated',
  'version.created',
  'webhook.test',
]
