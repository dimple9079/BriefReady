import { projectsApi } from '../api/endpoints'
import type { Language, MessageInput, ProjectOut, ProjectType, Tone } from '../api/types'

/**
 * Persist an Instant analysis conversation as a project and analyse it server-side, so review actions use the real
 * review endpoints (review is project-scoped in the Phase 1 API; see docs/DECISIONS.md D-017).
 */
export async function saveConversationAsProject(input: {
  name: string
  projectType: ProjectType
  language: Language
  tone: Tone
  conversation: { raw_text: string | null; messages: MessageInput[] | null }
  useLlm: boolean
}): Promise<ProjectOut> {
  const project = await projectsApi.create({
    name: input.name,
    description: null,
    project_type: input.projectType,
    language: input.language,
    tone: input.tone,
    raw_text: input.conversation.raw_text,
    messages: input.conversation.messages,
  })
  await projectsApi.analyze(project.id, { use_llm: input.useLlm, tone: input.tone, create_version: true, preserve_review: false })
  return project
}
