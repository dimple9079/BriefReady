"""Projects, conversations, saved analysis, brief and exports (persistent workspace)."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, BackgroundTasks, Response, status

from app.api.deps import DB, CurrentUser, LLMOverride
from app.core.errors import ERROR_RESPONSES
from app.schemas.analysis import ConversationInput
from app.schemas.brief import BriefResponse
from app.schemas.enums import MemberRole, Tone, WebhookEvent
from app.schemas.workspace import (
    ConversationOut,
    ConversationReplace,
    MessagesAppend,
    ProjectAnalysisOut,
    ProjectAnalyzeRequest,
    ProjectBriefRequest,
    ProjectCreate,
    ProjectList,
    ProjectOut,
    ProjectUpdate,
)
from app.services import export_service, version_service, webhook_service
from app.services import project_service as ps

router = APIRouter(prefix="/api/v1/projects", tags=["projects"], responses=ERROR_RESPONSES)


@router.get("", response_model=ProjectList)
async def list_projects(db: DB, user: CurrentUser) -> ProjectList:
    rows = await ps.repo.projects_for_user(db, user.id)
    items = await ps.project_outs(db, [(p, MemberRole(r)) for p, r in rows])
    return ProjectList(items=items, total=len(items))


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
async def create_project(body: ProjectCreate, db: DB, user: CurrentUser) -> ProjectOut:
    p = await ps.create_project(db, user, body)
    return await ps.project_out(db, p, MemberRole.owner)


@router.get("/{project_id}", response_model=ProjectOut)
async def get_project(project_id: str, db: DB, user: CurrentUser) -> ProjectOut:
    p, role = await ps.get_project(db, user, project_id)
    return await ps.project_out(db, p, role)


@router.patch("/{project_id}", response_model=ProjectOut)
async def update_project(project_id: str, body: ProjectUpdate, db: DB, user: CurrentUser) -> ProjectOut:
    p, role = await ps.get_project(db, user, project_id, MemberRole.editor)
    p = await ps.update_project(db, p, body)
    return await ps.project_out(db, p, role)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(project_id: str, db: DB, user: CurrentUser) -> Response:
    p, _ = await ps.get_project(db, user, project_id, MemberRole.owner)
    await ps.delete_project(db, p)
    return Response(status_code=204)


@router.post("/{project_id}/reset", response_model=ProjectOut, summary="Clear conversation, analysis, review and checklist (versions are kept)")
async def reset_project(project_id: str, db: DB, user: CurrentUser) -> ProjectOut:
    p, role = await ps.get_project(db, user, project_id, MemberRole.owner)
    await ps.reset_project(db, p)
    return await ps.project_out(db, p, role)


# ------------------------------------------------------------------ conversation


@router.get("/{project_id}/conversation", response_model=ConversationOut)
async def get_conversation(project_id: str, db: DB, user: CurrentUser) -> ConversationOut:
    p, _ = await ps.get_project(db, user, project_id)
    return ConversationOut(project_id=p.id, input_format=p.input_format, messages=await ps.load_messages(db, p.id))


@router.put("/{project_id}/conversation", response_model=ConversationOut, summary="Replace the stored conversation")
async def replace_conversation(project_id: str, body: ConversationReplace, db: DB, user: CurrentUser) -> ConversationOut:
    p, _ = await ps.get_project(db, user, project_id, MemberRole.editor)
    msgs = await ps.replace_conversation(db, p, ConversationInput(raw_text=body.raw_text, messages=body.messages))
    await db.commit()
    return ConversationOut(project_id=p.id, input_format=p.input_format, messages=msgs)


@router.post("/{project_id}/conversation/messages", response_model=ConversationOut, status_code=status.HTTP_201_CREATED,
             summary="Append messages (e.g. a new client reply) in order")
async def append_messages(project_id: str, body: MessagesAppend, db: DB, user: CurrentUser) -> ConversationOut:
    p, _ = await ps.get_project(db, user, project_id, MemberRole.editor)
    msgs = await ps.append_messages(db, p, body.messages)
    await db.commit()
    return ConversationOut(project_id=p.id, input_format=p.input_format, messages=msgs)


# ------------------------------------------------------------------ analysis


@router.post("/{project_id}/analyze", response_model=ProjectAnalysisOut,
             summary="Analyse the stored conversation and save findings, questions and checklist (review work is carried over by default)")
async def analyze_project(project_id: str, body: ProjectAnalyzeRequest, db: DB, user: CurrentUser, provider: LLMOverride,
                          background: BackgroundTasks) -> ProjectAnalysisOut:
    p, _ = await ps.get_project(db, user, project_id, MemberRole.editor)
    result, carried = await ps.analyze_project(db, user, p, use_llm=body.use_llm, tone=body.tone, provider_override=provider,
                                               preserve_review=body.preserve_review)
    version = None
    if body.create_version:
        version = await version_service.create_version(db, user, p, f"Analysis ({result.analysis_mode.value})")
    await db.commit()
    background.add_task(webhook_service.dispatch, p.id, WebhookEvent.analysis_completed,
                        {"analysis_id": p.current_analysis_id, "analysis_mode": result.analysis_mode.value,
                         "findings": len(result.findings), "coverage": result.coverage.model_dump(mode="json")})
    if version:
        background.add_task(webhook_service.dispatch, p.id, WebhookEvent.version_created, {"number": version.number, "label": version.label})
    state = await ps.current_state(db, p)
    assert state is not None and p.current_analysis_id
    return ProjectAnalysisOut(analysis_id=p.current_analysis_id, project_id=p.id, analysis=state, carried_over_reviews=carried)


@router.get("/{project_id}/analysis", response_model=ProjectAnalysisOut, summary="Current saved analysis with review state applied")
async def get_analysis(project_id: str, db: DB, user: CurrentUser) -> ProjectAnalysisOut:
    p, _ = await ps.get_project(db, user, project_id)
    state = await ps.current_state(db, p)
    if state is None or not p.current_analysis_id:
        raise ps.NotFound("The project has not been analysed yet.", code="no_analysis")
    return ProjectAnalysisOut(analysis_id=p.current_analysis_id, project_id=p.id, analysis=state)


@router.post("/{project_id}/brief", response_model=BriefResponse, summary="Generate the verified brief from saved, reviewed state")
async def project_brief(project_id: str, body: ProjectBriefRequest, db: DB, user: CurrentUser, background: BackgroundTasks) -> BriefResponse:
    p, _ = await ps.get_project(db, user, project_id)
    res = await ps.project_brief(db, p, body.tone, body.include_markdown)
    background.add_task(webhook_service.dispatch, p.id, WebhookEvent.brief_generated,
                        {"gate": res.brief.gate.model_dump(mode="json"), "coverage": res.brief.coverage.model_dump(mode="json")})
    return res


@router.get("/{project_id}/export/markdown", responses={200: {"content": {"text/markdown": {}}}})
async def export_markdown(project_id: str, db: DB, user: CurrentUser, tone: Tone | None = None) -> Response:
    p, _ = await ps.get_project(db, user, project_id)
    brief = (await ps.project_brief(db, p, tone, False)).brief
    return Response(export_service.to_markdown(brief), media_type="text/markdown; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{export_service.safe_filename(p.name, "md")}"'})


@router.get("/{project_id}/export/pdf", responses={200: {"content": {"application/pdf": {}}}})
async def export_pdf(project_id: str, db: DB, user: CurrentUser, tone: Tone | None = None) -> Response:
    p, _ = await ps.get_project(db, user, project_id)
    brief = (await ps.project_brief(db, p, tone, False)).brief
    return Response(await asyncio.to_thread(export_service.to_pdf, brief), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{export_service.safe_filename(p.name, "pdf")}"'})
