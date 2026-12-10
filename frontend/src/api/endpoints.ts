/**
 * Typed wrappers for every Phase 1 route the frontend uses. Paths and payloads follow docs/openapi.json exactly.
 */
import { del, download, get, patch, post, put } from './client'
import type {
  AnalysisSnapshot,
  AnalyzeRequest,
  AnalyzeResponse,
  BriefResponse,
  ChecklistItemOut,
  ChecklistOut,
  ConflictResolveRequest,
  ConversationOut,
  Coverage,
  FindingCreate,
  FindingList,
  FindingMutationOut,
  FindingReview,
  FindingStatus,
  FindingType,
  HealthOut,
  MemberOut,
  MemberRole,
  MessageInput,
  ProjectAnalysisOut,
  ProjectAnalyzeRequest,
  ProjectCreate,
  ProjectList,
  ProjectOut,
  ProjectUpdate,
  Question,
  QuestionList,
  QuestionUpdate,
  ReviewState,
  Sample,
  SampleList,
  SharedProjectOut,
  ShareLinkOut,
  TokenResponse,
  Tone,
  UserOut,
  VersionCompare,
  VersionDetail,
  VersionOut,
  WebhookCreate,
  WebhookDeliveryOut,
  WebhookOut,
  WebhookUpdate,
} from './types'

const enc = encodeURIComponent
const P = (id: string) => `/api/v1/projects/${enc(id)}`

export const systemApi = {
  health: () => get<HealthOut>('/health'),
}

/** Anonymous, stateless core (no account, nothing stored). */
export const coreApi = {
  samples: () => get<SampleList>('/api/v1/samples'),
  sample: (id: string) => get<Sample>(`/api/v1/samples/${enc(id)}`),
  analyze: (body: AnalyzeRequest) => post<AnalyzeResponse>('/api/v1/analyze', body),
  brief: (analysis: AnalysisSnapshot, tone: Tone) =>
    post<BriefResponse>('/api/v1/briefs/generate', { analysis, tone, include_markdown: true }),
  exportMarkdown: (analysis: AnalysisSnapshot, tone: Tone, filename?: string) =>
    download('post', '/api/v1/exports/markdown', 'briefready-brief.md', { analysis, tone, include_markdown: false, filename: filename ?? null }),
  exportPdf: (analysis: AnalysisSnapshot, tone: Tone, filename?: string) =>
    download('post', '/api/v1/exports/pdf', 'briefready-brief.pdf', { analysis, tone, include_markdown: false, filename: filename ?? null }),
}

export const authApi = {
  register: (body: { email: string; password: string; display_name: string }) => post<TokenResponse>('/api/v1/auth/register', body),
  login: (body: { email: string; password: string }) => post<TokenResponse>('/api/v1/auth/login', body),
  demo: () => post<TokenResponse>('/api/v1/auth/demo'),
  me: () => get<UserOut>('/api/v1/auth/me'),
}

export interface FindingFilters {
  status?: FindingStatus
  type?: FindingType
  review_state?: ReviewState
}

export const projectsApi = {
  list: () => get<ProjectList>('/api/v1/projects'),
  create: (body: ProjectCreate) => post<ProjectOut>('/api/v1/projects', body),
  get: (id: string) => get<ProjectOut>(P(id)),
  update: (id: string, body: ProjectUpdate) => patch<ProjectOut>(P(id), body),
  remove: (id: string) => del(P(id)),
  reset: (id: string) => post<ProjectOut>(`${P(id)}/reset`),

  conversation: (id: string) => get<ConversationOut>(`${P(id)}/conversation`),
  replaceConversation: (id: string, body: { raw_text?: string | null; messages?: MessageInput[] | null }) =>
    put<ConversationOut>(`${P(id)}/conversation`, body),
  appendMessages: (id: string, messages: MessageInput[]) => post<ConversationOut>(`${P(id)}/conversation/messages`, { messages }),

  analyze: (id: string, body: ProjectAnalyzeRequest) => post<ProjectAnalysisOut>(`${P(id)}/analyze`, body),
  analysis: (id: string) => get<ProjectAnalysisOut>(`${P(id)}/analysis`),
  brief: (id: string, tone: Tone | null) => post<BriefResponse>(`${P(id)}/brief`, { tone, include_markdown: true }),
  exportMarkdown: (id: string, tone: Tone) => download('get', `${P(id)}/export/markdown`, 'briefready-brief.md', undefined, { tone }),
  exportPdf: (id: string, tone: Tone) => download('get', `${P(id)}/export/pdf`, 'briefready-brief.pdf', undefined, { tone }),

  findings: (id: string, filters: FindingFilters = {}) => get<FindingList>(`${P(id)}/findings`, { params: filters }),
  addFinding: (id: string, body: FindingCreate) => post<FindingMutationOut>(`${P(id)}/findings`, body),
  review: (id: string, findingId: string, body: FindingReview) =>
    post<FindingMutationOut>(`${P(id)}/findings/${enc(findingId)}/review`, body),
  resolveConflict: (id: string, findingId: string, body: ConflictResolveRequest) =>
    post<FindingMutationOut>(`${P(id)}/conflicts/${enc(findingId)}/resolve`, body),

  questions: (id: string, tone?: Tone) => get<QuestionList>(`${P(id)}/questions`, { params: tone ? { tone } : {} }),
  updateQuestion: (id: string, qid: string, body: QuestionUpdate) => patch<Question>(`${P(id)}/questions/${enc(qid)}`, body),
  coverage: (id: string) => get<Coverage>(`${P(id)}/coverage`),

  checklist: (id: string) => get<ChecklistOut>(`${P(id)}/checklist`),
  addChecklistItem: (id: string, label: string) => post<ChecklistItemOut>(`${P(id)}/checklist`, { label }),
  updateChecklistItem: (id: string, itemId: string, body: { done?: boolean | null; label?: string | null }) =>
    patch<ChecklistItemOut>(`${P(id)}/checklist/${enc(itemId)}`, body),
  removeChecklistItem: (id: string, itemId: string) => del(`${P(id)}/checklist/${enc(itemId)}`),

  versions: (id: string) => get<VersionOut[]>(`${P(id)}/versions`),
  createVersion: (id: string, label: string | null) => post<VersionOut>(`${P(id)}/versions`, { label }),
  version: (id: string, n: number) => get<VersionDetail>(`${P(id)}/versions/${n}`),
  compareVersions: (id: string, from: number, to: number) =>
    get<VersionCompare>(`${P(id)}/versions/compare`, { params: { from, to } }),

  members: (id: string) => get<MemberOut[]>(`${P(id)}/members`),
  addMember: (id: string, email: string, role: MemberRole) => post<MemberOut>(`${P(id)}/members`, { email, role }),
  updateMember: (id: string, userId: string, role: MemberRole) => patch<MemberOut>(`${P(id)}/members/${enc(userId)}`, { role }),
  removeMember: (id: string, userId: string) => del(`${P(id)}/members/${enc(userId)}`),

  shareLinks: (id: string) => get<ShareLinkOut[]>(`${P(id)}/share-links`),
  createShareLink: (id: string, expiresInDays: number | null) =>
    post<ShareLinkOut>(`${P(id)}/share-links`, { expires_in_days: expiresInDays }),
  revokeShareLink: (id: string, linkId: string) => del(`${P(id)}/share-links/${enc(linkId)}`),

  webhooks: (id: string) => get<WebhookOut[]>(`${P(id)}/webhooks`),
  createWebhook: (id: string, body: WebhookCreate) => post<WebhookOut>(`${P(id)}/webhooks`, body),
  updateWebhook: (id: string, hookId: string, body: WebhookUpdate) => patch<WebhookOut>(`${P(id)}/webhooks/${enc(hookId)}`, body),
  removeWebhook: (id: string, hookId: string) => del(`${P(id)}/webhooks/${enc(hookId)}`),
  testWebhook: (id: string, hookId: string) => post<Record<string, unknown>>(`${P(id)}/webhooks/${enc(hookId)}/test`),
  deliveries: (id: string, hookId: string) => get<WebhookDeliveryOut[]>(`${P(id)}/webhooks/${enc(hookId)}/deliveries`),
}

export const sharedApi = {
  get: (token: string) => get<SharedProjectOut>(`/api/v1/shared/${enc(token)}`),
}
