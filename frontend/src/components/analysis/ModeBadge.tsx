import { Cpu, Sparkles } from 'lucide-react'
import type { AnalysisMode, LLMStatus } from '../../api/types'
import { modeLabel } from '../../lib/labels'

/** Honest label of how an analysis was produced. Rules-only output is never presented as AI output. */
export function ModeBadge({ mode, llm }: { mode: AnalysisMode; llm?: LLMStatus | null }) {
  const ai = mode === 'llm_enhanced'
  const detail =
    mode === 'rules_only'
      ? 'Deterministic rules ran on your text. No conversation content was sent to an AI provider.'
      : mode === 'rules_fallback'
        ? `The AI step was attempted but did not complete${llm?.fallback_reason ? ` (${llm.fallback_reason})` : ''}. These results come from the rules engine only.`
        : `Rules engine plus ${llm?.model ?? 'a configured model'}: ${llm?.accepted ?? 0} AI suggestion(s) passed verification, ${llm?.rejected ?? 0} were rejected.`
  return (
    <span title={detail} className="inline-flex items-center gap-1.5 rounded-full border-[1.5px] border-line bg-surface px-3 py-1 text-xs font-semibold text-ink">
      {ai ? <Sparkles size={14} aria-hidden="true" className="text-accent-ink" /> : <Cpu size={14} aria-hidden="true" className="text-muted" />}
      {modeLabel[mode]}
      <span className="sr-only">. {detail}</span>
    </span>
  )
}

export function modeExplanation(mode: AnalysisMode, llm?: LLMStatus | null): string {
  if (mode === 'rules_only') return 'Deterministic rules ran on your text. No conversation content was sent to an AI provider.'
  if (mode === 'rules_fallback') return `The AI step did not complete${llm?.fallback_reason ? ` (${llm.fallback_reason})` : ''}, so these results come from the rules engine only.`
  return `Rules engine plus ${llm?.model ?? 'a configured model'}. Every AI suggestion was re-verified against your text.`
}
