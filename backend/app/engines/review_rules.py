"""Pure review rules shared by the review service and re-analysis carry-over."""

from __future__ import annotations

from app.schemas.analysis import Finding
from app.schemas.enums import FindingStatus, FindingType, ReviewState

CONFLICT_MARK = "confirmed->conflict"


def sync_conflict_members(findings: list[Finding]) -> None:
    """Members flagged by conflict detection follow the state of their conflicts:
    - while any linked conflict is unresolved they stay `conflict`;
    - once every linked conflict is resolved in their favour (chosen evidence) they become `confirmed`;
    - once every linked conflict is rejected (not a real conflict) they return to `confirmed`;
    - the losing side of a resolved conflict stays `conflict` and is excluded from the brief (V5)."""
    conflicts = {f.id: f for f in findings if f.type == FindingType.conflict and f.review_state != ReviewState.rejected}
    for f in findings:
        if f.type == FindingType.conflict or f.review_state != ReviewState.pending and f.original is not None:
            continue
        if not any(a.startswith(CONFLICT_MARK) for a in f.verification.adjustments):
            continue
        linked = [conflicts[r] for r in f.related_finding_ids if r in conflicts]
        if not linked:
            f.status = FindingStatus.confirmed
        elif all(c.resolution and c.resolution.chosen_evidence_id and c.resolution.chosen_evidence_id in f.evidence_ids for c in linked):
            f.status = FindingStatus.confirmed
        else:
            f.status = FindingStatus.conflict
