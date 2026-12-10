"""Stage 6: interactive review (accept / edit / reject / relabel / add / resolve) and question & checklist updates."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFound, Unprocessable
from app.engines.coverage import compute_coverage
from app.engines.evidence import EvidenceRegistry
from app.engines.lexicon import get_lexicon
from app.engines.review_rules import sync_conflict_members
from app.engines.verification import reverify
from app.models import Analysis, ChecklistItem, FindingRecord, Project, User
from app.repositories import workspace as repo
from app.schemas.analysis import ConflictResolution, Coverage, Finding, FindingOriginal, Question
from app.schemas.enums import FindingSource, FindingStatus, FindingType, ReviewAction, ReviewState, Tone
from app.schemas.workspace import ChecklistUpdate, ConflictResolveRequest, FindingCreate, FindingReview, QuestionUpdate
from app.services import project_service as ps


def _now() -> datetime:
    return datetime.now(UTC)


def _remember_original(f: Finding) -> None:
    if f.original is None:
        f.original = FindingOriginal(type=f.type, status=f.status, title=f.title, statement=f.statement)


def _apply_type_status(f: Finding, new_type: FindingType, new_status: FindingStatus) -> None:
    if new_status == FindingStatus.confirmed and new_type in (FindingType.vague_term, FindingType.missing_decision, FindingType.conflict):
        raise Unprocessable(f"A {new_type.value} finding cannot be confirmed. Change its type too (for example to feature or constraint).",
                            code="invalid_relabel")
    if new_type == FindingType.conflict and f.type != FindingType.conflict:
        raise Unprocessable("Findings cannot be relabelled into conflicts; conflicts require incompatible evidence.", code="invalid_relabel")
    if f.type == FindingType.conflict and new_type != FindingType.conflict:
        raise Unprocessable("Conflicts are settled with the resolve endpoint or rejected, not relabelled.", code="invalid_relabel")
    if new_status == FindingStatus.conflict and new_type != FindingType.conflict:
        raise Unprocessable("Only detected conflicts can have status conflict.", code="invalid_relabel")
    f.type, f.status = new_type, new_status


async def _load(db: AsyncSession, p: Project) -> tuple[Analysis, list[FindingRecord], list[Finding]]:
    a = await ps._analysis_row(db, p)
    recs, findings = await ps.load_findings(db, a.id)
    return a, recs, findings


async def _save(db: AsyncSession, p: Project, a: Analysis, recs: list[FindingRecord], findings: list[Finding], user: User) -> Coverage:
    sync_conflict_members(findings)
    reverify(findings, ps.messages_of(a), ps.evidence_of(a), get_lexicon())
    by_key = {r.finding_key: r for r in recs}
    for i, f in enumerate(findings):
        rec = by_key.get(f.id)
        data = f.model_dump(mode="json")
        if rec is None:
            db.add(FindingRecord(project_id=p.id, analysis_id=a.id, finding_key=f.id, position=i, type=f.type.value,
                                 status=f.status.value, review_state=f.review_state.value, data=data, updated_by=user.id))
        elif rec.data != data:
            rec.data, rec.type, rec.status, rec.review_state, rec.updated_by = data, f.type.value, f.status.value, f.review_state.value, user.id
    p.updated_at = _now()
    await db.flush()
    _, questions = await ps.load_questions(db, a.id, Tone(p.tone))
    return compute_coverage(findings, questions)


def _find(findings: list[Finding], key: str) -> Finding:
    f = next((x for x in findings if x.id == key), None)
    if f is None:
        raise NotFound(f"Finding {key} not found.")
    return f


async def review_finding(db: AsyncSession, user: User, p: Project, key: str, body: FindingReview) -> tuple[Finding, Coverage]:
    a, recs, findings = await _load(db, p)
    f = _find(findings, key)
    act = body.action
    if act == ReviewAction.reset:
        if f.review_state == ReviewState.added_by_user:
            raise Unprocessable("User-added findings cannot be reset; delete or reject them instead.", code="invalid_review_action")
        if f.original:
            f.type, f.status, f.title, f.statement = f.original.type, f.original.status, f.original.title, f.original.statement
        f.original, f.resolution, f.review_state, f.reviewer_note = None, None, ReviewState.pending, None
    elif act == ReviewAction.accept:
        if f.review_state != ReviewState.added_by_user:
            f.review_state = ReviewState.accepted
    elif act == ReviewAction.reject:
        _remember_original(f)
        f.review_state = ReviewState.rejected
    elif act == ReviewAction.edit:
        _remember_original(f)
        if body.type or body.status:
            _apply_type_status(f, body.type or f.type, body.status or f.status)
        if body.title:
            f.title = body.title
        if body.statement is not None:
            f.statement = body.statement
        if body.severity:
            f.severity = body.severity
        if f.review_state != ReviewState.added_by_user:
            f.review_state = ReviewState.edited
    elif act == ReviewAction.relabel:
        if not (body.type or body.status):
            raise Unprocessable("relabel requires type and/or status.", code="invalid_review_action")
        _remember_original(f)
        _apply_type_status(f, body.type or f.type, body.status or f.status)
        if f.review_state != ReviewState.added_by_user:
            f.review_state = ReviewState.edited
    if body.note is not None:
        f.reviewer_note = body.note
    f.reviewed_by, f.reviewed_at = user.id, _now()
    coverage = await _save(db, p, a, recs, findings, user)
    await db.commit()
    return _find(findings, key), coverage


async def add_finding(db: AsyncSession, user: User, p: Project, body: FindingCreate) -> tuple[Finding, Coverage]:
    a, recs, findings = await _load(db, p)
    if body.type == FindingType.conflict:
        raise Unprocessable("Conflicts are detected from evidence and cannot be added manually.", code="invalid_finding")
    if body.status == FindingStatus.confirmed and body.type in (FindingType.vague_term, FindingType.missing_decision):
        raise Unprocessable(f"A {body.type.value} finding cannot be confirmed.", code="invalid_finding")
    evidence_ids: list[str] = []
    if body.evidence_quote:
        reg = EvidenceRegistry(ps.messages_of(a), ps.evidence_of(a))
        ev = reg.locate(body.evidence_message_id, body.evidence_quote)
        if ev is None:
            raise Unprocessable("evidence_quote is not a verbatim part of the conversation.", code="evidence_not_found")
        evidence_ids = [ev.id]
        payload = dict(a.payload)
        payload["evidence"] = [e.model_dump(mode="json") for e in reg.items]
        a.payload = payload
    next_n = max((int(f.id[1:]) for f in findings if f.id[1:].isdigit()), default=0) + 1
    f = Finding(id=f"F{next_n}", type=body.type, status=body.status, severity=body.severity, title=body.title, statement=body.statement,
                polarity=body.polarity, evidence_ids=evidence_ids, rationale="Added by reviewer.", source=FindingSource.user,
                review_state=ReviewState.added_by_user, reviewer_note=body.note, reviewed_by=user.id, reviewed_at=_now())
    findings.append(f)
    coverage = await _save(db, p, a, recs, findings, user)
    if f.status == FindingStatus.confirmed and f.type in (FindingType.deliverable, FindingType.feature):
        items = await repo.checklist(db, p.id)
        db.add(ChecklistItem(project_id=p.id, position=len(items), label=f.title, finding_key=f.id, added_by_user=True))
    await db.commit()
    return f, coverage


async def resolve_conflict(db: AsyncSession, user: User, p: Project, key: str, body: ConflictResolveRequest) -> tuple[Finding, Coverage]:
    a, recs, findings = await _load(db, p)
    f = _find(findings, key)
    if f.type != FindingType.conflict:
        raise Unprocessable(f"{key} is not a conflict.", code="not_a_conflict")
    if body.chosen_evidence_id and (not f.conflict or body.chosen_evidence_id not in {s.evidence_id for s in f.conflict.sides}):
        raise Unprocessable("chosen_evidence_id must be one of the conflict's sides.", code="invalid_resolution")
    _remember_original(f)
    f.resolution = ConflictResolution(chosen_evidence_id=body.chosen_evidence_id, resolution_text=body.resolution_text, note=body.note,
                                      resolved_by=user.id, resolved_at=_now())
    f.review_state = ReviewState.accepted
    f.reviewed_by, f.reviewed_at = user.id, _now()
    coverage = await _save(db, p, a, recs, findings, user)
    await db.commit()
    return f, coverage


async def update_question(db: AsyncSession, p: Project, key: str, body: QuestionUpdate) -> Question:
    a = await ps._analysis_row(db, p)
    rec = await repo.question(db, a.id, key)
    if rec is None:
        raise NotFound(f"Question {key} not found.")
    q = Question.model_validate(rec.data)
    upd = body.model_dump(exclude_unset=True)
    if upd.get("answered") is False:
        upd.setdefault("answer", None)
    if upd.get("answer"):
        upd.setdefault("answered", True)
    q = q.model_copy(update=upd)
    q = Question.model_validate(q.model_dump())
    rec.data = q.model_dump(mode="json")
    p.updated_at = _now()
    await db.commit()
    return q.model_copy(update={"text": q.text_formal if Tone(p.tone) == Tone.formal else q.text_short})


async def add_checklist_item(db: AsyncSession, p: Project, label: str) -> ChecklistItem:
    items = await repo.checklist(db, p.id)
    item = ChecklistItem(project_id=p.id, position=len(items), label=label.strip(), added_by_user=True)
    db.add(item)
    await db.commit()
    return item


async def update_checklist_item(db: AsyncSession, p: Project, item_id: str, body: ChecklistUpdate) -> ChecklistItem:
    item = await db.get(ChecklistItem, item_id)
    if item is None or item.project_id != p.id:
        raise NotFound("Checklist item not found.")
    if body.done is not None:
        item.done = body.done
    if body.label is not None:
        item.label = body.label.strip()
    await db.commit()
    return item


async def delete_checklist_item(db: AsyncSession, p: Project, item_id: str) -> None:
    item = await db.get(ChecklistItem, item_id)
    if item is None or item.project_id != p.id:
        raise NotFound("Checklist item not found.")
    await db.delete(item)
    await db.commit()
