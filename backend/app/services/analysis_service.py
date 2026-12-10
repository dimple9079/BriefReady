"""Stateless core workflow: samples, analysis and brief generation. No database access."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel

from app.core.config import Settings, get_settings
from app.engines.brief import generate_brief, render_markdown
from app.engines.lexicon import get_lexicon
from app.engines.llm.base import LLMProvider
from app.engines.llm.openai_compatible import OpenAICompatibleProvider
from app.engines.pipeline import run_analysis
from app.schemas.analysis import AnalysisSnapshot, AnalyzeRequest, AnalyzeResponse, ConversationInput, StrictModel
from app.schemas.brief import BriefResponse
from app.schemas.enums import Language, ProjectType, Tone

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "samples.json"


class Sample(StrictModel):
    id: str
    title: str
    description: str
    project_type: ProjectType
    language: Language
    tone: Tone
    conversation: ConversationInput


class SampleList(BaseModel):
    items: list[Sample]


@lru_cache
def load_samples() -> list[Sample]:
    data = json.loads(FIXTURES.read_text(encoding="utf-8"))
    return [Sample.model_validate(s) for s in data["samples"]]


def get_sample(sample_id: str) -> Sample | None:
    return next((s for s in load_samples() if s.id == sample_id), None)


class ProviderChoice(BaseModel):
    model_config = {"arbitrary_types_allowed": True}
    provider: object | None
    configured: bool
    unavailable_reason: str | None


def choose_provider(settings: Settings, override: LLMProvider | None = None) -> ProviderChoice:
    if override is not None:
        return ProviderChoice(provider=override, configured=True, unavailable_reason=None)
    if not settings.llm_partially_configured:
        return ProviderChoice(provider=None, configured=False, unavailable_reason=None)
    if not settings.llm_api_key:
        return ProviderChoice(provider=None, configured=True, unavailable_reason="missing_api_key")
    if not (settings.llm_base_url and settings.llm_model):
        return ProviderChoice(provider=None, configured=True, unavailable_reason="provider_error")
    return ProviderChoice(provider=OpenAICompatibleProvider(settings.llm_api_key, settings.llm_base_url, settings.llm_model,
                                                            settings.llm_timeout_seconds, settings.llm_max_retries),
                          configured=True, unavailable_reason=None)


async def analyze(req: AnalyzeRequest, provider_override: LLMProvider | None = None) -> AnalyzeResponse:
    choice = choose_provider(get_settings(), provider_override)
    provider = choice.provider if req.use_llm else None
    reason = choice.unavailable_reason if req.use_llm else None
    return await run_analysis(req, get_lexicon(), provider, llm_configured=choice.configured,  # type: ignore[arg-type]
                              llm_unavailable_reason=reason)


def build_brief(snapshot: AnalysisSnapshot, tone: Tone, include_markdown: bool = True) -> BriefResponse:
    brief = generate_brief(snapshot, tone, get_lexicon())
    return BriefResponse(brief=brief, markdown=render_markdown(brief) if include_markdown else None)
