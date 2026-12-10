"""Resolution Coverage Meter.

needs_resolution: findings whose extracted status was unclear, missing or conflict
(and members of conflicts are counted once, via the conflict finding).

A finding counts as resolved when any of the following holds:
  * it was relabelled to confirmed by the reviewer,
  * it is a conflict with a recorded resolution,
  * it was rejected by the reviewer (marked not applicable),
  * a linked client question has been answered.
Accepting an unclear finding as-is does NOT resolve it: acceptance only
acknowledges that the ambiguity is real.
"""

from __future__ import annotations

from app.schemas.analysis import Coverage, Finding, Question
from app.schemas.enums import FindingStatus, FindingType, ReviewState

OPEN = {FindingStatus.unclear, FindingStatus.missing, FindingStatus.conflict}


def _initial_status(f: Finding) -> FindingStatus:
    return f.original.status if f.original else f.status


def is_resolved(f: Finding, answered_findings: set[str]) -> bool:
    if f.review_state == ReviewState.rejected:
        return True
    if f.type == FindingType.conflict and f.resolution and (f.resolution.chosen_evidence_id or f.resolution.resolution_text):
        return True
    if f.status == FindingStatus.confirmed and _initial_status(f) in OPEN:
        return True
    return f.id in answered_findings


def compute_coverage(findings: list[Finding], questions: list[Question]) -> Coverage:
    answered = {fid for q in questions if q.answered for fid in q.finding_ids}
    conflict_members = {fid for f in findings if f.type == FindingType.conflict for fid in f.related_finding_ids}
    needing = [f for f in findings if _initial_status(f) in OPEN and f.id not in conflict_members
               and f.review_state != ReviewState.added_by_user]
    resolved = sum(1 for f in needing if is_resolved(f, answered))
    reviewed = sum(1 for f in findings if f.review_state != ReviewState.pending)
    total = len(findings)
    by_status: dict[str, int] = {s.value: 0 for s in FindingStatus}
    by_review: dict[str, int] = {s.value: 0 for s in ReviewState}
    for f in findings:
        by_status[f.status.value] += 1
        by_review[f.review_state.value] += 1
    return Coverage(
        total_findings=total,
        needs_resolution=len(needing),
        resolved=resolved,
        resolution_percent=round(100.0 * resolved / len(needing), 1) if needing else 100.0,
        reviewed=reviewed,
        review_percent=round(100.0 * reviewed / total, 1) if total else 100.0,
        by_status=by_status,
        by_review_state=by_review,
        open_questions=sum(1 for q in questions if not q.answered and not q.dismissed),
    )
