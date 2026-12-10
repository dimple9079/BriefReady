"""Stage 5: V1-V5 verification and the V6 final brief gate.

V1-V6 are verification *stages*; they are unrelated to evidence IDs (E1..En).

V1 Source-span      every evidence quote is an exact slice of its message.
V2 Semantic support the terms that triggered the finding occur in its evidence.
V3 Status           the status is consistent with type, evidence and hedging.
V4 Inference        concrete specifics (numbers, months) are grounded in evidence.
V5 Conflict         conflicts are backed by incompatible evidence; members of an
                    unresolved conflict cannot be presented as confirmed.
V6 Final gate       only confirmed findings that pass V1-V5 (and are not
                    rejected) may enter confirmed-only brief sections.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.engines.conflicts import incompatible
from app.engines.lexicon import Lexicon
from app.engines.text import content_tokens, specifics
from app.schemas.analysis import Evidence, Finding, Message, StageCheck, StageSummary, VerificationReport
from app.schemas.enums import FindingSource, FindingStatus, FindingType, ReviewState
from app.schemas.enums import VerificationResult as VR

STAGES = [("V1", "Source-span verification"), ("V2", "Semantic support verification"), ("V3", "Status verification"),
          ("V4", "Unsupported inference verification"), ("V5", "Conflict verification")]
NON_CONFIRMABLE = {FindingType.vague_term, FindingType.missing_decision, FindingType.conflict}


def _ok(detail: str = "") -> StageCheck:
    return StageCheck(result=VR.passed, detail=detail)


def _fail(detail: str) -> StageCheck:
    return StageCheck(result=VR.failed, detail=detail)


def _na(detail: str = "") -> StageCheck:
    return StageCheck(result=VR.not_applicable, detail=detail)


def reviewer_authored(f: Finding) -> bool:
    return f.source == FindingSource.user or f.review_state in (ReviewState.edited, ReviewState.added_by_user)


@dataclass
class Context:
    messages: dict[str, Message]
    evidence: dict[str, Evidence]
    lex: Lexicon
    conflicts: list[Finding] = field(default_factory=list)

    @classmethod
    def build(cls, messages: list[Message], evidence: list[Evidence], findings: list[Finding], lex: Lexicon) -> Context:
        return cls({m.id: m for m in messages}, {e.id: e for e in evidence}, lex,
                   [f for f in findings if f.type == FindingType.conflict and f.review_state != ReviewState.rejected])

    def quotes(self, f: Finding) -> list[str]:
        return [self.evidence[e].quote for e in f.evidence_ids if e in self.evidence]


def v1(f: Finding, ctx: Context) -> StageCheck:
    if not f.evidence_ids:
        if f.type == FindingType.missing_decision or reviewer_authored(f):
            return _na("No client evidence claimed.")
        return _fail("Finding has no supporting evidence.")
    for eid in f.evidence_ids:
        ev = ctx.evidence.get(eid)
        if ev is None:
            return _fail(f"Evidence {eid} does not exist.")
        msg = ctx.messages.get(ev.message_id)
        if msg is None:
            return _fail(f"Evidence {eid} references unknown message {ev.message_id}.")
        if not (0 <= ev.start < ev.end <= len(msg.text)) or msg.text[ev.start:ev.end] != ev.quote:
            return _fail(f"Evidence {eid} quote is not an exact span of {ev.message_id}.")
    return _ok(f"{len(f.evidence_ids)} evidence span(s) match the source text exactly.")


def v2(f: Finding, ctx: Context) -> StageCheck:
    if reviewer_authored(f):
        return _na("Reviewer-authored content.")
    if f.type == FindingType.missing_decision or f.type == FindingType.conflict:
        return _na()
    quotes = ctx.quotes(f)
    if not quotes:
        return _fail("No evidence text to support the finding.")
    joined = " ".join(quotes).lower()
    if f.matched_terms:
        missing = [t for t in f.matched_terms if t.lower() not in joined]
        if missing:
            return _fail(f"Terms not found in evidence: {', '.join(missing)}.")
        return _ok("Triggering terms occur in the evidence.")
    title_tokens = content_tokens(re.sub(r"^[A-Za-z ]+:\s*", "", f.title))
    if not title_tokens:
        return _fail("Finding has no checkable content.")
    overlap = len(title_tokens & content_tokens(joined)) / len(title_tokens)
    if overlap >= 0.5:
        return _ok(f"{overlap:.0%} of the finding's key terms occur in the evidence.")
    return _fail(f"Only {overlap:.0%} of the finding's key terms occur in the evidence.")


def v3(f: Finding, ctx: Context) -> StageCheck:
    if f.review_state != ReviewState.pending and f.original and f.status != f.original.status:
        return _ok(f"Status set by reviewer ({f.original.status.value} -> {f.status.value}).")
    if f.review_state == ReviewState.added_by_user:
        return _ok("Status set by reviewer.")
    if f.status == FindingStatus.confirmed:
        if f.type in NON_CONFIRMABLE:
            return _fail(f"A {f.type.value} finding cannot be confirmed.")
        if not f.evidence_ids:
            return _fail("Confirmed findings need client evidence.")
        if not reviewer_authored(f):
            for q in ctx.quotes(f):
                h = ctx.lex.hedge.search(q)
                if h:
                    return _fail(f'Evidence is hedged ("{h.group(0)}").')
        return _ok("Confirmed by firm client wording.")
    if f.status == FindingStatus.missing:
        if f.type != FindingType.missing_decision and f.evidence_ids:
            return _fail("Missing items cannot carry client evidence.")
        return _ok("Absent from the conversation; no client statement is claimed.")
    if f.status == FindingStatus.conflict:
        if f.type == FindingType.conflict and len(set(f.evidence_ids)) < 2:
            return _fail("A conflict needs at least two evidence spans.")
        return _ok()
    if f.status == FindingStatus.unclear:
        if not f.evidence_ids and not reviewer_authored(f):
            return _fail("Unclear findings must point to the unclear wording.")
        return _ok()
    return _fail("Unknown status.")


def v4(f: Finding, ctx: Context) -> StageCheck:
    if reviewer_authored(f):
        return _na("Reviewer-authored content.")
    if f.type in (FindingType.missing_decision, FindingType.conflict):
        return _na()
    claimed = specifics(f.title + " " + f.statement)
    grounded = specifics(" ".join(ctx.quotes(f)))
    extra = sorted(claimed - grounded)
    if extra:
        return _fail(f"Specifics not present in the evidence: {', '.join(extra)}.")
    if f.source == FindingSource.llm and f.statement and f.statement not in " ".join(ctx.quotes(f)):
        return _fail("LLM statement is not a verbatim client quote.")
    return _ok("No unsupported specifics.")


def conflicts_for(f: Finding, ctx: Context) -> list[Finding]:
    return [c for c in ctx.conflicts if f.id in c.related_finding_ids]


def v5(f: Finding, ctx: Context) -> StageCheck:
    if f.type == FindingType.conflict:
        d = f.conflict
        if d is None or len(d.sides) < 2:
            return _fail("Conflict has fewer than two sides.")
        if len({s.evidence_id for s in d.sides}) < 2:
            return _fail("Conflict sides share the same evidence.")
        for s in d.sides:
            if s.evidence_id not in f.evidence_ids or s.evidence_id not in ctx.evidence:
                return _fail(f"Conflict side {s.evidence_id} has no evidence record.")
        if not d.slot:
            return _fail("Conflict is not tied to a decision slot and cannot be verified deterministically.")
        vals = [s.value for s in d.sides]
        if not any(incompatible(d.slot, a, b) for i, a in enumerate(vals) for b in vals[i + 1:]):
            return _fail("Conflict sides are compatible.")
        if f.resolution and (f.resolution.chosen_evidence_id or f.resolution.resolution_text):
            return _ok("Incompatible evidence verified; conflict resolved by reviewer.")
        return _ok("Incompatible evidence verified.")
    linked = conflicts_for(f, ctx)
    if not linked:
        return _na()
    for c in linked:
        r = c.resolution
        if not r or not (r.chosen_evidence_id or r.resolution_text):
            return _fail(f"Part of unresolved conflict {c.id}.")
        if r.chosen_evidence_id not in f.evidence_ids:
            return _fail(f"Not chosen when conflict {c.id} was resolved.")
    return _ok("Chosen side of a resolved conflict.")


def run_checks(f: Finding, ctx: Context) -> None:
    ver = f.verification
    ver.V1, ver.V2, ver.V3, ver.V4, ver.V5 = v1(f, ctx), v2(f, ctx), v3(f, ctx), v4(f, ctx), v5(f, ctx)


def effective_status(f: Finding, ctx: Context) -> FindingStatus:
    """Members of a conflict that the reviewer resolved in their favour count as confirmed."""
    if f.status == FindingStatus.conflict and f.type != FindingType.conflict:
        linked = conflicts_for(f, ctx)
        if linked and all(c.resolution and c.resolution.chosen_evidence_id in f.evidence_ids for c in linked):
            return FindingStatus.confirmed
    return f.status


def gate_reason(f: Finding, ctx: Context) -> str | None:
    """V6: return None when the finding may enter confirmed-only sections, else the reason."""
    if f.review_state == ReviewState.rejected:
        return "Rejected by reviewer."
    if effective_status(f, ctx) != FindingStatus.confirmed:
        linked = conflicts_for(f, ctx)
        if f.status == FindingStatus.conflict and linked:
            ids = ", ".join(c.id for c in linked)
            resolved = all(c.resolution and (c.resolution.chosen_evidence_id or c.resolution.resolution_text) for c in linked)
            return (f"Not the chosen statement when conflict {ids} was resolved." if resolved
                    else f"Part of unresolved conflict {ids}; resolve it to include the chosen value.")
        return f"Status is {f.status.value}."
    if f.type in NON_CONFIRMABLE:
        return f"{f.type.value} findings are never confirmed requirements."
    for stage, _ in STAGES:
        chk = getattr(f.verification, stage)
        if chk.result == VR.failed:
            return f"{stage} failed: {chk.detail}"
    return None


def verify_for_analysis(findings: list[Finding], messages: list[Message], evidence: list[Evidence], lex: Lexicon) -> tuple[list[Finding], int, int]:
    """Verify freshly extracted findings, applying safe downgrades.

    Returns (kept findings, adjustments, discarded candidates). LLM candidates that
    fail V1, V2 or V4 are discarded; rules findings are downgraded instead.
    """
    ctx = Context.build(messages, evidence, findings, lex)
    kept: list[Finding] = []
    adjustments = discarded = 0
    for f in findings:
        run_checks(f, ctx)
        ver = f.verification
        if f.source == FindingSource.llm and VR.failed in (ver.V1.result, ver.V2.result, ver.V4.result):
            discarded += 1
            continue
        if f.type == FindingType.conflict and ver.V5.result == VR.failed:
            ver.adjustments.append(f"conflict->unclear (V5: {ver.V5.detail})")
            f.status = FindingStatus.unclear
            f.title = f.title if f.title.startswith("Possible conflict") else f"Possible conflict (unverified): {f.title}"
            adjustments += 1
        if f.status == FindingStatus.confirmed and (ver.V3.result == VR.failed or ver.V2.result == VR.failed or ver.V4.result == VR.failed):
            failing = next(s for s in ("V2", "V3", "V4") if getattr(ver, s).result == VR.failed)
            ver.adjustments.append(f"confirmed->unclear ({failing}: {getattr(ver, failing).detail})")
            f.status = FindingStatus.unclear
            adjustments += 1
        run_checks(f, ctx)
        kept.append(f)
    ctx = Context.build(messages, evidence, kept, lex)
    for f in kept:
        run_checks(f, ctx)
        f.brief_eligible = gate_reason(f, ctx) is None
    return kept, adjustments, discarded


def reverify(findings: list[Finding], messages: list[Message], evidence: list[Evidence], lex: Lexicon) -> Context:
    """Re-run V1-V5 on a (possibly reviewed) snapshot without changing statuses."""
    ctx = Context.build(messages, evidence, findings, lex)
    for f in findings:
        run_checks(f, ctx)
        f.brief_eligible = gate_reason(f, ctx) is None
    return ctx


def summarise(findings: list[Finding], adjustments: int, discarded: int) -> VerificationReport:
    stages = []
    for stage, name in STAGES:
        s = StageSummary(stage=stage, name=name)
        for f in findings:
            r = getattr(f.verification, stage).result
            if r == VR.passed:
                s.passed += 1
            elif r == VR.failed:
                s.failed += 1
            else:
                s.not_applicable += 1
        stages.append(s)
    eligible = sum(1 for f in findings if f.brief_eligible)
    stages.append(StageSummary(stage="V6", name="Final brief gate", passed=eligible,
                               failed=sum(1 for f in findings if not f.brief_eligible and f.type not in NON_CONFIRMABLE),
                               not_applicable=sum(1 for f in findings if f.type in NON_CONFIRMABLE)))
    return VerificationReport(stages=stages, adjustments=adjustments, discarded_candidates=discarded, brief_eligible=eligible)
