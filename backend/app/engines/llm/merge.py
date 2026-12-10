"""Turn LLM proposals into candidate findings. Nothing here grants 'confirmed':
every candidate goes through V1-V5 like any other finding, and candidates whose
quotes are not verbatim are dropped before verification."""

from __future__ import annotations

from app.engines.evidence import EvidenceRegistry
from app.engines.llm.base import LLMResult
from app.schemas.analysis import Finding
from app.schemas.enums import FindingSource, FindingStatus, FindingType, Severity

SEVERITY = {FindingType.deliverable: Severity.high, FindingType.conflict: Severity.high, FindingType.date: Severity.high}


def _key(f: Finding) -> str:
    return f"{f.type.value}:{f.title.lower().strip()}"


def llm_candidates(result: LLMResult, registry: EvidenceRegistry, existing: list[Finding]) -> tuple[list[Finding], int]:
    """Return (new candidate findings, rejected count)."""
    taken = {_key(f) for f in existing}
    taken_spans = {(f.type, e) for f in existing for e in f.evidence_ids}
    out: list[Finding] = []
    rejected = 0
    for c in result.findings:
        if c.type == FindingType.missing_decision:
            if c.status != FindingStatus.missing:
                rejected += 1
                continue
            cand = Finding(id="", type=c.type, status=c.status, severity=Severity.medium, title=f"Not stated: {c.title}",
                           rationale=c.rationale, source=FindingSource.llm)
            if any(f.type == FindingType.missing_decision and c.title.lower() in f.title.lower() for f in existing) or _key(cand) in taken:
                continue
            out.append(cand)
            taken.add(_key(cand))
            continue
        evs = []
        for q in c.quotes:
            ev = registry.locate(q.message_id, q.quote)
            if ev is None:
                evs = []
                break
            evs.append(ev)
        if not evs:
            rejected += 1  # V1 failure before it can enter the analysis
            continue
        if c.type == FindingType.conflict:
            # LLM conflicts are not slot-verifiable; V5 will downgrade them to unclear.
            status = FindingStatus.conflict
        else:
            status = c.status if c.status != FindingStatus.missing else FindingStatus.unclear
        cand = Finding(id="", type=c.type, status=status, severity=SEVERITY.get(c.type, Severity.medium), title=c.title,
                       statement=evs[0].quote, evidence_ids=[e.id for e in evs], rationale=c.rationale or "Proposed by LLM.",
                       source=FindingSource.llm)
        if _key(cand) in taken or all((c.type, e.id) in taken_spans for e in evs):
            continue
        out.append(cand)
        taken.add(_key(cand))
    return out, rejected
