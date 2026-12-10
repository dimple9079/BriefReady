"""Carry reviewer work from a previous analysis into a fresh one.

Re-analysing a project (for example after new client messages arrive) must not
silently discard review decisions. Findings are matched on stable content, not on
positional IDs (which change when messages are added):

    key = (original type, original title lower-cased, sorted (message_id, quote) evidence)

Missing decisions have no evidence and match on (type, title). Matched findings
inherit review_state, reviewer edits, notes and conflict resolutions (the chosen
evidence ID is remapped to the new evidence ID for the same quote). User-added
findings are re-appended; their evidence is re-located verbatim or dropped.
Questions carry `answered/answer/dismissed` when their formal text matches, and
checklist items keep `done` when the label matches. A finding that no longer
exists (because the client wording changed) is not carried; that is intentional,
because review decisions must stay tied to real evidence.
"""

from __future__ import annotations

from app.engines.evidence import EvidenceRegistry
from app.schemas.analysis import ConflictResolution, Evidence, Finding, Message, Question
from app.schemas.enums import ReviewState

Key = tuple[str, str, tuple[tuple[str, str], ...]]


def _key(f: Finding, ev: dict[str, Evidence]) -> Key:
    ftype = f.original.type if f.original else f.type
    title = f.original.title if f.original else f.title
    spans = tuple(sorted((ev[e].message_id, ev[e].quote) for e in f.evidence_ids if e in ev))
    return (ftype.value, title.strip().lower(), spans)


def carry_findings(old: list[Finding], old_ev: list[Evidence], new: list[Finding], new_messages: list[Message],
                   new_ev: list[Evidence]) -> tuple[list[Finding], list[Evidence], int]:
    """Return (findings, evidence, carried_count). `new` is modified in place and extended."""
    old_by_id = {e.id: e for e in old_ev}
    registry = EvidenceRegistry(new_messages, new_ev)
    new_by_id = {e.id: e for e in registry.items}
    index = {_key(f, new_by_id): f for f in new}

    def remap(eid: str | None) -> str | None:
        if not eid or eid not in old_by_id:
            return None
        e = old_by_id[eid]
        found = registry.locate(e.message_id, e.quote)
        return found.id if found else None

    carried = 0
    next_n = max((int(f.id[1:]) for f in new if f.id[1:].isdigit()), default=0)
    for o in old:
        if o.review_state == ReviewState.pending:
            continue
        if o.review_state == ReviewState.added_by_user:
            ids = [i for i in (remap(e) for e in o.evidence_ids) if i]
            next_n += 1
            new.append(o.model_copy(update={"id": f"F{next_n}", "evidence_ids": ids, "related_finding_ids": []}, deep=True))
            carried += 1
            continue
        target = index.get(_key(o, old_by_id))
        if target is None:
            continue
        resolution = None
        if o.resolution:
            chosen = remap(o.resolution.chosen_evidence_id)
            if o.resolution.chosen_evidence_id and chosen is None and not o.resolution.resolution_text:
                continue  # the chosen client statement no longer exists
            resolution = ConflictResolution(**{**o.resolution.model_dump(), "chosen_evidence_id": chosen})
        target.review_state = o.review_state
        target.reviewer_note, target.reviewed_by, target.reviewed_at = o.reviewer_note, o.reviewed_by, o.reviewed_at
        if o.original is not None:
            target.original = o.original.model_copy()
            target.type, target.status, target.title, target.statement = o.type, o.status, o.title, o.statement
            target.severity = o.severity
        target.resolution = resolution
        carried += 1
    return new, registry.items, carried


def carry_questions(old: list[Question], new: list[Question]) -> None:
    by_text = {q.text_formal.strip().lower(): q for q in old}
    for q in new:
        o = by_text.get(q.text_formal.strip().lower())
        if o is not None:
            q.answered, q.answer, q.dismissed = o.answered, o.answer, o.dismissed
