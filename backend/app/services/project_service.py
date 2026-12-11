"""Projects, conversations and saved analyses (persistent workspace)."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import Forbidden, NotFound, Unprocessable
from app.engines.brief import generate_brief, render_markdown
from app.engines.coverage import compute_coverage
from app.engines.lexicon import get_lexicon
from app.engines.llm.base import LLMProvider
from app.engines.parser import parse_conversation
from app.engines.questions import retone
from app.engines.review_rules import sync_conflict_members
from app.engines.verification import reverify, summarise
from app.models import Analysis, ChecklistItem, FindingRecord, Project, ProjectMember, ProjectMessage, QuestionRecord, User
from app.repositories import workspace as repo
from app.schemas.analysis import (
    AnalysisSnapshot,
    AnalyzeRequest,
    AnalyzeResponse,
    ConversationInput,
    Evidence,
    Finding,
    Message,
    MessageInput,
    Question,
)
from app.schemas.brief import BriefResponse, ChecklistEntry
from app.schemas.enums import FindingStatus, FindingType, Language, MemberRole, ProjectType, ReviewState, Tone
from app.schemas.workspace import ChecklistItemOut, ProjectCreate, ProjectOut, ProjectUpdate
from app.services import analysis_service
from app.services.carryover import carry_findings, carry_questions

ROLE_RANK = {MemberRole.viewer: 1, MemberRole.editor: 2, MemberRole.owner: 3}


# ------------------------------------------------------------------ access


async def get_project(db: AsyncSession, user: User, project_id: str, min_role: MemberRole = MemberRole.viewer) -> tuple[Project, MemberRole]:
    project = await db.get(Project, project_id)
    m = await repo.membership(db, project_id, user.id) if project else None
    if project is None or m is None:
        raise NotFound("Project not found.")
    role = MemberRole(m.role)
    if ROLE_RANK[role] < ROLE_RANK[min_role]:
        raise Forbidden(f"This action requires the {min_role.value} role.", code="insufficient_role")
    return project, role


async def project_outs(db: AsyncSession, rows: list[tuple[Project, MemberRole]]) -> list[ProjectOut]:
    """Build ProjectOut for many projects with a fixed number of queries (no per-project N+1).

    resolution_percent only depends on finding statuses/review states and question answers, so it is computed
    from the stored records directly. Read-time re-verification never changes statuses, so the result is
    identical to the coverage in the full analysis state, without loading the analysis payload.
    """
    ids = [p.id for p, _ in rows]
    analysis_ids = [p.current_analysis_id for p, _ in rows if p.current_analysis_id]
    counts = await repo.message_counts(db, ids)
    latest = await repo.latest_version_numbers(db, ids)
    fdata = await repo.finding_data_for_analyses(db, analysis_ids)
    qdata = await repo.question_data_for_analyses(db, analysis_ids)
    out = []
    for p, role in rows:
        pct = None
        if p.current_analysis_id and fdata.get(p.current_analysis_id) is not None:
            cov = compute_coverage([Finding.model_validate(d) for d in fdata[p.current_analysis_id]],
                                   [Question.model_validate(d) for d in qdata.get(p.current_analysis_id, [])])
            pct = cov.resolution_percent
        out.append(ProjectOut(id=p.id, name=p.name, description=p.description, project_type=ProjectType(p.project_type),
                              language=Language(p.language), tone=Tone(p.tone), owner_id=p.owner_id, role=role,
                              message_count=counts.get(p.id, 0), has_analysis=p.current_analysis_id is not None,
                              resolution_percent=pct, latest_version=latest.get(p.id) or None,
                              created_at=p.created_at, updated_at=p.updated_at))
    return out


async def project_out(db: AsyncSession, p: Project, role: MemberRole) -> ProjectOut:
    return (await project_outs(db, [(p, role)]))[0]


# ------------------------------------------------------------------ projects


async def create_project(db: AsyncSession, user: User, body: ProjectCreate) -> Project:
    p = Project(owner_id=user.id, name=body.name.strip(), description=body.description, project_type=body.project_type.value,
                language=body.language.value, tone=body.tone.value)
    db.add(p)
    await db.flush()
    db.add(ProjectMember(project_id=p.id, user_id=user.id, role=MemberRole.owner.value))
    if body.raw_text is not None or body.messages is not None:
        await replace_conversation(db, p, ConversationInput(raw_text=body.raw_text, messages=body.messages))
    await db.commit()
    return p


async def update_project(db: AsyncSession, p: Project, body: ProjectUpdate) -> Project:
    for field, value in body.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(p, field, value.value if hasattr(value, "value") else value)
    await db.commit()
    await db.refresh(p)
    return p


async def delete_project(db: AsyncSession, p: Project) -> None:
    await db.delete(p)
    await db.commit()


async def reset_project(db: AsyncSession, p: Project) -> None:
    """Clear conversation, analysis, review and checklist state. Versions are kept as history."""
    p.current_analysis_id = None
    p.input_format = None
    await db.flush()
    await repo.clear_analysis_state(db, p.id)
    await repo.clear_messages(db, p.id)
    await db.commit()


# ------------------------------------------------------------------ conversation


def _to_message(m: ProjectMessage) -> Message:
    return Message(id=m.message_key, index=m.position, sender=m.sender, timestamp=m.timestamp, text=m.text,
                   raw_start=m.raw_start, raw_end=m.raw_end, language=m.language)


async def load_messages(db: AsyncSession, project_id: str) -> list[Message]:
    return [_to_message(m) for m in await repo.messages(db, project_id)]


async def replace_conversation(db: AsyncSession, p: Project, conv: ConversationInput) -> list[Message]:
    messages, fmt, _ = parse_conversation(conv, get_lexicon())
    await repo.clear_messages(db, p.id)
    await db.flush()
    for m in messages:
        db.add(ProjectMessage(project_id=p.id, position=m.index, message_key=m.id, sender=m.sender, timestamp=m.timestamp,
                              text=m.text, raw_start=m.raw_start, raw_end=m.raw_end, language=m.language))
    p.input_format = fmt
    await db.flush()
    return messages


async def append_messages(db: AsyncSession, p: Project, new: list[MessageInput]) -> list[Message]:
    existing = await load_messages(db, p.id)
    used = {m.id for m in existing}
    combined = [MessageInput(id=m.id, sender=m.sender, timestamp=m.timestamp, text=m.text) for m in existing]
    for m in new:
        if m.id and m.id in used:
            raise Unprocessable(f"Message id '{m.id}' already exists in this project.", code="duplicate_message_id")
    combined.extend(new)
    conv = ConversationInput(messages=combined)  # re-validates total limits
    messages, _, _ = parse_conversation(conv, get_lexicon())
    for m in messages[len(existing):]:
        db.add(ProjectMessage(project_id=p.id, position=m.index, message_key=m.id, sender=m.sender, timestamp=m.timestamp,
                              text=m.text, language=m.language))
    if p.input_format is None:
        p.input_format = "messages"
    await db.flush()
    return messages


# ------------------------------------------------------------------ analysis persistence


async def analyze_project(db: AsyncSession, user: User, p: Project, *, use_llm: bool, tone: Tone | None,
                          provider_override: LLMProvider | None = None, preserve_review: bool = True) -> tuple[AnalyzeResponse, int]:
    """Analyse the stored conversation. Returns (result, number of review decisions carried over)."""
    stored = await load_messages(db, p.id)
    if not stored:
        raise Unprocessable("The project has no conversation to analyse.", code="empty_conversation")
    if tone:
        p.tone = tone.value
    req = AnalyzeRequest(
        conversation=ConversationInput(messages=[MessageInput(id=m.id, sender=m.sender, timestamp=m.timestamp, text=m.text) for m in stored]),
        project_type=ProjectType(p.project_type), language=Language(p.language), tone=Tone(p.tone), use_llm=use_llm, project_name=p.name,
    )
    result = await analysis_service.analyze(req, provider_override)
    by_id = {m.id: m for m in stored}
    result.messages = [m.model_copy(update={"raw_start": by_id[m.id].raw_start, "raw_end": by_id[m.id].raw_end}) for m in result.messages]

    carried = 0
    previous = await current_state(db, p) if preserve_review and p.current_analysis_id else None
    done_labels = {c.label.strip().lower() for c in await repo.checklist(db, p.id) if c.done} if preserve_review else set()
    user_items = [c.label for c in await repo.checklist(db, p.id) if c.added_by_user and not c.finding_key] if preserve_review else []
    if previous is not None:
        findings, evidence, carried = carry_findings(previous.findings, previous.evidence, result.findings, result.messages, result.evidence)
        carry_questions(previous.questions, result.questions)
        sync_conflict_members(findings)
        reverify(findings, result.messages, evidence, get_lexicon())
        result.findings, result.evidence = findings, evidence
        result.coverage = compute_coverage(findings, result.questions)
        result.verification = summarise(findings, result.verification.adjustments, result.verification.discarded_candidates)

    await repo.clear_analysis_state(db, p.id)
    await db.flush()
    a = Analysis(id=result.analysis_id.replace("-", ""), project_id=p.id, created_by=user.id, analysis_mode=result.analysis_mode.value,
                 payload=result.model_dump(mode="json"))
    db.add(a)
    await db.flush()
    for i, f in enumerate(result.findings):
        db.add(FindingRecord(project_id=p.id, analysis_id=a.id, finding_key=f.id, position=i, type=f.type.value, status=f.status.value,
                             review_state=f.review_state.value, data=f.model_dump(mode="json")))
    for i, q in enumerate(result.questions):
        db.add(QuestionRecord(project_id=p.id, analysis_id=a.id, question_key=q.id, position=i, data=q.model_dump(mode="json")))
    brief = generate_brief(AnalysisSnapshot.from_analysis(result), Tone(p.tone), get_lexicon())
    for i, c in enumerate(brief.deliverables_checklist):
        db.add(ChecklistItem(project_id=p.id, position=i, label=c.label, finding_key=c.finding_id, done=c.label.strip().lower() in done_labels))
    for j, label in enumerate(user_items, len(brief.deliverables_checklist)):
        db.add(ChecklistItem(project_id=p.id, position=j, label=label, added_by_user=True, done=label.strip().lower() in done_labels))
    p.current_analysis_id = a.id
    await db.flush()
    return result, carried


async def _analysis_row(db: AsyncSession, p: Project) -> Analysis:
    if not p.current_analysis_id:
        raise NotFound("The project has not been analysed yet.", code="no_analysis")
    a = await db.get(Analysis, p.current_analysis_id)
    if a is None:
        raise NotFound("The project has not been analysed yet.", code="no_analysis")
    return a


async def load_findings(db: AsyncSession, analysis_id: str) -> tuple[list[FindingRecord], list[Finding]]:
    recs = await repo.findings(db, analysis_id)
    return recs, [Finding.model_validate(r.data) for r in recs]


async def load_questions(db: AsyncSession, analysis_id: str, tone: Tone) -> tuple[list[QuestionRecord], list[Question]]:
    recs = await repo.questions(db, analysis_id)
    return recs, retone([Question.model_validate(r.data) for r in recs], tone)


def evidence_of(a: Analysis) -> list[Evidence]:
    return [Evidence.model_validate(e) for e in a.payload.get("evidence", [])]


def messages_of(a: Analysis) -> list[Message]:
    return [Message.model_validate(m) for m in a.payload.get("messages", [])]


async def current_state(db: AsyncSession, p: Project) -> AnalyzeResponse | None:
    if not p.current_analysis_id:
        return None
    a = await _analysis_row(db, p)
    _, findings = await load_findings(db, a.id)
    _, questions = await load_questions(db, a.id, Tone(p.tone))
    base = AnalyzeResponse.model_validate(a.payload)
    reverify(findings, base.messages, evidence_of(a), get_lexicon())
    adjustments = base.verification.adjustments
    return base.model_copy(update={
        "findings": findings, "questions": questions, "evidence": evidence_of(a), "tone": Tone(p.tone),
        "coverage": compute_coverage(findings, questions), "project_name": p.name,
        "not_stated": [f.title.removeprefix("Not stated: ") for f in findings if f.type == FindingType.missing_decision
                       and f.status == FindingStatus.missing and f.review_state != ReviewState.rejected],
        "verification": summarise(findings, adjustments, base.verification.discarded_candidates),
    })


async def snapshot(db: AsyncSession, p: Project) -> AnalysisSnapshot:
    state = await current_state(db, p)
    if state is None:
        raise NotFound("The project has not been analysed yet.", code="no_analysis")
    return AnalysisSnapshot.from_analysis(state)


def checklist_out(items: list[ChecklistItem]) -> list[ChecklistItemOut]:
    return [ChecklistItemOut(id=c.id, label=c.label, finding_id=c.finding_key, done=c.done, added_by_user=c.added_by_user, position=c.position)
            for c in items]


async def project_brief(db: AsyncSession, p: Project, tone: Tone | None, include_markdown: bool = True) -> BriefResponse:
    snap = await snapshot(db, p)
    brief = generate_brief(snap, tone or Tone(p.tone), get_lexicon())
    # Persisted checklist state (done flags, user-added items) replaces the computed one.
    items = await repo.checklist(db, p.id)
    if items:
        eligible = {f.id for f in snap.findings}
        brief.deliverables_checklist = [ChecklistEntry(id=c.id, label=c.label, finding_id=c.finding_key, done=c.done)
                                        for c in items if c.finding_key is None or c.finding_key in eligible]
    return BriefResponse(brief=brief, markdown=render_markdown(brief) if include_markdown else None)


async def seed_demo_project(db: AsyncSession, user: User) -> Project:
    sample = analysis_service.get_sample("bakery-whatsapp-hinglish")
    assert sample is not None
    p = Project(owner_id=user.id, name="Demo: Bakery website", description=sample.description, project_type=sample.project_type.value,
                language=sample.language.value, tone=sample.tone.value)
    db.add(p)
    await db.flush()
    db.add(ProjectMember(project_id=p.id, user_id=user.id, role=MemberRole.owner.value))
    await replace_conversation(db, p, sample.conversation)
    await analyze_project(db, user, p, use_llm=False, tone=None)
    from app.services import version_service

    await version_service.create_version(db, user, p, "Initial analysis")
    return p
