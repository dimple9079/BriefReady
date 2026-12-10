"""Stage 6 review actions, questions, checklist and the Resolution Coverage Meter."""

from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Response, status

from app.api.deps import DB, CurrentUser
from app.core.errors import ERROR_RESPONSES, NotFound
from app.engines.coverage import compute_coverage
from app.repositories import workspace as repo
from app.schemas.analysis import Coverage, Question
from app.schemas.enums import FindingStatus, FindingType, MemberRole, ReviewState, Tone, WebhookEvent
from app.schemas.workspace import (
    ChecklistCreate,
    ChecklistItemOut,
    ChecklistOut,
    ChecklistUpdate,
    ConflictResolveRequest,
    FindingCreate,
    FindingList,
    FindingMutationOut,
    FindingReview,
    QuestionList,
    QuestionUpdate,
)
from app.services import project_service as ps
from app.services import review_service, webhook_service

router = APIRouter(prefix="/api/v1/projects/{project_id}", tags=["review"], responses=ERROR_RESPONSES)


@router.get("/findings", response_model=FindingList)
async def list_findings(project_id: str, db: DB, user: CurrentUser, status: FindingStatus | None = None,
                        type: FindingType | None = None, review_state: ReviewState | None = None) -> FindingList:  # noqa: A002
    p, _ = await ps.get_project(db, user, project_id)
    state = await ps.current_state(db, p)
    if state is None:
        raise NotFound("The project has not been analysed yet.", code="no_analysis")
    items = [f for f in state.findings if (status is None or f.status == status) and (type is None or f.type == type)
             and (review_state is None or f.review_state == review_state)]
    return FindingList(items=items, coverage=state.coverage)


@router.post("/findings", response_model=FindingMutationOut, status_code=status.HTTP_201_CREATED,
             summary="Add a user-created finding (review_state=added_by_user)")
async def add_finding(project_id: str, body: FindingCreate, db: DB, user: CurrentUser) -> FindingMutationOut:
    p, _ = await ps.get_project(db, user, project_id, MemberRole.editor)
    f, cov = await review_service.add_finding(db, user, p, body)
    return FindingMutationOut(finding=f, coverage=cov)


@router.post("/findings/{finding_id}/review", response_model=FindingMutationOut,
             summary="accept | edit | reject | relabel | reset a finding")
async def review_finding(project_id: str, finding_id: str, body: FindingReview, db: DB, user: CurrentUser,
                         background: BackgroundTasks) -> FindingMutationOut:
    p, _ = await ps.get_project(db, user, project_id, MemberRole.editor)
    f, cov = await review_service.review_finding(db, user, p, finding_id, body)
    background.add_task(webhook_service.dispatch, p.id, WebhookEvent.finding_reviewed,
                        {"finding_id": f.id, "action": body.action.value, "review_state": f.review_state.value, "status": f.status.value})
    return FindingMutationOut(finding=f, coverage=cov)


@router.post("/conflicts/{finding_id}/resolve", response_model=FindingMutationOut,
             summary="Resolve a conflict by choosing one side's evidence or entering the agreed value")
async def resolve_conflict(project_id: str, finding_id: str, body: ConflictResolveRequest, db: DB, user: CurrentUser,
                           background: BackgroundTasks) -> FindingMutationOut:
    p, _ = await ps.get_project(db, user, project_id, MemberRole.editor)
    f, cov = await review_service.resolve_conflict(db, user, p, finding_id, body)
    background.add_task(webhook_service.dispatch, p.id, WebhookEvent.conflict_resolved,
                        {"finding_id": f.id, "resolution": f.resolution.model_dump(mode="json") if f.resolution else None})
    return FindingMutationOut(finding=f, coverage=cov)


@router.get("/questions", response_model=QuestionList)
async def list_questions(project_id: str, db: DB, user: CurrentUser, tone: Tone | None = None) -> QuestionList:
    p, _ = await ps.get_project(db, user, project_id)
    a = await ps._analysis_row(db, p)
    t = tone or Tone(p.tone)
    _, qs = await ps.load_questions(db, a.id, t)
    return QuestionList(items=qs, tone=t)


@router.patch("/questions/{question_id}", response_model=Question)
async def update_question(project_id: str, question_id: str, body: QuestionUpdate, db: DB, user: CurrentUser) -> Question:
    p, _ = await ps.get_project(db, user, project_id, MemberRole.editor)
    return await review_service.update_question(db, p, question_id, body)


@router.get("/coverage", response_model=Coverage, summary="Resolution Coverage Meter")
async def coverage(project_id: str, db: DB, user: CurrentUser) -> Coverage:
    p, _ = await ps.get_project(db, user, project_id)
    a = await ps._analysis_row(db, p)
    _, findings = await ps.load_findings(db, a.id)
    _, qs = await ps.load_questions(db, a.id, Tone(p.tone))
    return compute_coverage(findings, qs)


def _checklist(items) -> ChecklistOut:
    out = ps.checklist_out(items)
    return ChecklistOut(items=out, done=sum(1 for i in out if i.done), total=len(out))


@router.get("/checklist", response_model=ChecklistOut)
async def get_checklist(project_id: str, db: DB, user: CurrentUser) -> ChecklistOut:
    p, _ = await ps.get_project(db, user, project_id)
    return _checklist(await repo.checklist(db, p.id))


@router.post("/checklist", response_model=ChecklistItemOut, status_code=status.HTTP_201_CREATED)
async def add_checklist_item(project_id: str, body: ChecklistCreate, db: DB, user: CurrentUser) -> ChecklistItemOut:
    p, _ = await ps.get_project(db, user, project_id, MemberRole.editor)
    return ps.checklist_out([await review_service.add_checklist_item(db, p, body.label)])[0]


@router.patch("/checklist/{item_id}", response_model=ChecklistItemOut)
async def update_checklist_item(project_id: str, item_id: str, body: ChecklistUpdate, db: DB, user: CurrentUser) -> ChecklistItemOut:
    p, _ = await ps.get_project(db, user, project_id, MemberRole.editor)
    return ps.checklist_out([await review_service.update_checklist_item(db, p, item_id, body)])[0]


@router.delete("/checklist/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_checklist_item(project_id: str, item_id: str, db: DB, user: CurrentUser) -> Response:
    p, _ = await ps.get_project(db, user, project_id, MemberRole.editor)
    await review_service.delete_checklist_item(db, p, item_id)
    return Response(status_code=204)
