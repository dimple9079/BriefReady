"""Orchestrates stages 1-5 (+ question generation) into an AnalyzeResponse."""

from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import UTC, datetime

from app.engines.ambiguity import detect_missing
from app.engines.conflicts import ConflictDetector
from app.engines.coverage import compute_coverage
from app.engines.evidence import EvidenceRegistry
from app.engines.extractor import RuleExtractor
from app.engines.lexicon import Lexicon
from app.engines.llm.base import LLMError, LLMProvider
from app.engines.llm.merge import llm_candidates
from app.engines.parser import parse_conversation
from app.engines.questions import build_questions
from app.engines.verification import summarise, verify_for_analysis
from app.schemas.analysis import AnalyzeRequest, AnalyzeResponse, Finding, LLMStatus
from app.schemas.enums import AnalysisMode, FindingStatus, FindingType, Language

log = logging.getLogger("briefready.pipeline")


def _dedupe(findings: list[Finding]) -> list[Finding]:
    """Merge restatements: same type/title/polarity/status share one finding with several evidence IDs."""
    merged: dict[tuple, Finding] = {}
    out: list[Finding] = []
    for f in findings:
        if f.type in (FindingType.missing_decision, FindingType.conflict):
            out.append(f)
            continue
        key = (f.type, f.title.lower(), f.polarity, f.status, f.value)
        if key in merged:
            tgt = merged[key]
            for e in f.evidence_ids:
                if e not in tgt.evidence_ids:
                    tgt.evidence_ids.append(e)
            for t in f.matched_terms:
                if t not in tgt.matched_terms:
                    tgt.matched_terms.append(t)
            continue
        merged[key] = f
        out.append(f)
    return out


def _order_key(f: Finding, ev_pos: dict[str, tuple[int, int]]) -> tuple:
    if f.type == FindingType.missing_decision:
        return (2, 0, 0)
    pos = min((ev_pos.get(e, (10**6, 0)) for e in f.evidence_ids), default=(10**6, 0))
    return (1 if f.type == FindingType.conflict else 0, *pos)


def _extract_stage(req: AnalyzeRequest, lex: Lexicon):
    messages, fmt, warnings = parse_conversation(req.conversation, lex)
    registry = EvidenceRegistry(messages)
    extracted = RuleExtractor(lex, registry).extract(messages)
    return messages, fmt, warnings, registry, extracted


async def run_analysis(req: AnalyzeRequest, lex: Lexicon, provider: LLMProvider | None, *, llm_configured: bool,
                       llm_unavailable_reason: str | None = None) -> AnalyzeResponse:
    # CPU-bound stages run in a worker thread so one large analysis never stalls the event loop for other requests.
    messages, fmt, warnings, registry, extracted = await asyncio.to_thread(_extract_stage, req, lex)

    status = LLMStatus(configured=llm_configured, attempted=False, succeeded=False)
    mode = AnalysisMode.rules_only
    if not req.use_llm:
        status.fallback_reason = "disabled_by_request" if llm_configured else None
    elif provider is not None:
        status.attempted = True
        status.model = provider.model
        try:
            result, raw = await provider.extract(messages, req.project_type)
            cands, rejected = llm_candidates(result, registry, extracted)
            status.proposed = raw
            status.rejected = rejected + (raw - len(result.findings))
            extracted.extend(cands)
            status.succeeded = True
            mode = AnalysisMode.llm_enhanced
        except LLMError as exc:
            log.warning("LLM unavailable, using rules only: %s", exc.reason)
            status.fallback_reason = exc.reason
            mode = AnalysisMode.rules_fallback
        except Exception:  # noqa: BLE001 - provider must never break the core workflow
            log.exception("Unexpected LLM failure")
            status.fallback_reason = "provider_error"
            mode = AnalysisMode.rules_fallback
    elif llm_unavailable_reason:
        status.fallback_reason = llm_unavailable_reason
        mode = AnalysisMode.rules_fallback

    return await asyncio.to_thread(_finish, req, lex, messages, fmt, warnings, registry, extracted, status, mode)


def _finish(req: AnalyzeRequest, lex: Lexicon, messages, fmt, warnings, registry, extracted, status: LLMStatus,
            mode: AnalysisMode) -> AnalyzeResponse:
    findings = _dedupe(extracted)

    # Conflicts are detected on firm statements, then members are flagged.
    detector = ConflictDetector(lex, registry, messages)
    pairs = detector.detect(findings)
    findings.extend(detect_missing(req.project_type, findings, messages, lex))
    for conflict, _ in pairs:
        findings.append(conflict)

    msg_index = {m.id: m.index for m in messages}
    ev_pos = {e.id: (msg_index[e.message_id], e.start) for e in registry.items}
    findings.sort(key=lambda f: _order_key(f, ev_pos))
    for i, f in enumerate(findings, 1):
        f.id = f"F{i}"
    for conflict, members in pairs:
        conflict.related_finding_ids = [m.id for m in members]
        for m in members:
            if conflict.id not in m.related_finding_ids:
                m.related_finding_ids.append(conflict.id)
            if m.status == FindingStatus.confirmed:
                m.status = FindingStatus.conflict
                m.verification.adjustments.append(f"confirmed->conflict (V5: part of {conflict.id})")

    findings, adjustments, discarded = verify_for_analysis(findings, messages, registry.items, lex)
    adjustments += sum(len(ms) for _, ms in pairs)
    for i, f in enumerate(findings, 1):  # keep IDs contiguous after discards
        if f.id != f"F{i}":
            old, new = f.id, f"F{i}"
            f.id = new
            for g in findings:
                g.related_finding_ids = [new if r == old else r for r in g.related_finding_ids]
    if status.succeeded:
        status.rejected += discarded
        status.accepted = sum(1 for f in findings if f.source.value == "llm")

    used_ev = {e for f in findings for e in f.evidence_ids}
    evidence = [e for e in registry.items if e.id in used_ev]
    order = {m.id: m.index for m in messages}
    questions = build_questions(findings, evidence, lex, req.tone, order)
    coverage = compute_coverage(findings, questions)

    langs = {m.language for m in messages}
    detected = "mixed" if len(langs) > 1 else next(iter(langs))
    if req.language == Language.en and "hinglish" in langs:
        warnings.append("Language was set to English but Hinglish wording was detected; Hinglish cues were still applied.")
    if fmt == "single" and len(messages[0].text) > 400:
        warnings.append("The conversation was treated as a single message. Number messages or use WhatsApp format for message-level references.")

    return AnalyzeResponse(
        analysis_id=str(uuid.uuid4()), created_at=datetime.now(UTC), analysis_mode=mode, llm=status,
        project_type=req.project_type, project_name=req.project_name, language_requested=req.language,
        language_detected=detected, tone=req.tone, messages=messages, evidence=evidence, findings=findings,
        questions=questions, not_stated=[f.title.removeprefix("Not stated: ") for f in findings if f.type == FindingType.missing_decision],
        verification=summarise(findings, adjustments, discarded), coverage=coverage, warnings=warnings,
    )
