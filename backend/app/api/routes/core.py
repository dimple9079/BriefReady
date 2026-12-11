"""Anonymous, stateless core API. No account and no database record is required."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, Response
from pydantic import BaseModel
from sqlalchemy import text

from app.api.deps import LLMOverride
from app.core.config import get_settings
from app.core.errors import ERROR_RESPONSES, NotFound
from app.db.session import get_session_factory
from app.schemas.analysis import AnalyzeRequest, AnalyzeResponse
from app.schemas.brief import BriefGenerateRequest, BriefResponse, ExportRequest
from app.services import analysis_service, export_service
from app.services.analysis_service import Sample, SampleList

router = APIRouter()


class HealthOut(BaseModel):
    status: str
    version: str
    environment: str
    database: str
    llm_configured: bool
    default_analysis_mode: str


@router.get("/health", response_model=HealthOut, tags=["system"], summary="Liveness and dependency status")
async def health() -> HealthOut:
    s = get_settings()
    db_status = "ok"
    try:
        async with get_session_factory()() as db:
            await db.execute(text("SELECT 1"))
    except Exception:  # noqa: BLE001
        db_status = "unavailable"
    llm_ready = bool(s.llm_api_key and s.llm_base_url and s.llm_model)
    return HealthOut(status="ok", version=s.api_version, environment=s.environment, database=db_status,
                     llm_configured=llm_ready, default_analysis_mode="llm_enhanced" if llm_ready else "rules_only")


@router.get("/api/v1/samples", response_model=SampleList, tags=["core"], summary="Instant Demo sample conversations")
async def list_samples() -> SampleList:
    return SampleList(items=analysis_service.load_samples())


@router.get("/api/v1/samples/{sample_id}", response_model=Sample, tags=["core"], responses=ERROR_RESPONSES)
async def get_sample(sample_id: str) -> Sample:
    s = analysis_service.get_sample(sample_id)
    if s is None:
        raise NotFound("Sample not found.")
    return s


@router.post("/api/v1/analyze", response_model=AnalyzeResponse, tags=["core"], responses=ERROR_RESPONSES,
             summary="Run the full analysis (stages 1-5 + questions). Stateless.")
async def analyze(body: AnalyzeRequest, provider: LLMOverride) -> AnalyzeResponse:
    return await analysis_service.analyze(body, provider)


@router.post("/api/v1/briefs/generate", response_model=BriefResponse, tags=["core"], responses=ERROR_RESPONSES,
             summary="Generate the verified, confirmed-only brief from a reviewed analysis snapshot. Stateless.")
async def generate_brief(body: BriefGenerateRequest) -> BriefResponse:
    return await asyncio.to_thread(analysis_service.build_brief, body.analysis, body.tone, body.include_markdown)


@router.post("/api/v1/exports/markdown", tags=["exports"], responses={200: {"content": {"text/markdown": {}}}, **ERROR_RESPONSES},
             summary="Export a brief generated from a snapshot as Markdown. Stateless.")
async def export_markdown(body: ExportRequest) -> Response:
    brief = (await asyncio.to_thread(analysis_service.build_brief, body.analysis, body.tone, False)).brief
    name = export_service.safe_filename(body.filename or brief.project_name, "md")
    return Response(export_service.to_markdown(brief), media_type="text/markdown; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.post("/api/v1/exports/pdf", tags=["exports"], responses={200: {"content": {"application/pdf": {}}}, **ERROR_RESPONSES},
             summary="Export a brief generated from a snapshot as PDF. Stateless.")
async def export_pdf(body: ExportRequest) -> Response:
    brief = (await asyncio.to_thread(analysis_service.build_brief, body.analysis, body.tone, False)).brief
    name = export_service.safe_filename(body.filename or brief.project_name, "pdf")
    return Response(await asyncio.to_thread(export_service.to_pdf, brief), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})
