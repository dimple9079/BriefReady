"""Optional LLM path: verification of proposals and rules fallback for every failure mode."""

import asyncio
import json

import httpx
import pytest

from app.core.config import Settings
from app.engines.lexicon import get_lexicon
from app.engines.llm.base import LLMError, parse_result
from app.engines.llm.openai_compatible import OpenAICompatibleProvider
from app.engines.pipeline import run_analysis
from app.schemas.analysis import AnalyzeRequest
from app.schemas.enums import ProjectType
from app.services.analysis_service import choose_provider

CONVO = "We need a website with a gallery. Budget is 30k."


class FakeProvider:
    model = "fake-model"

    def __init__(self, payload=None, error: Exception | None = None):
        self.payload = payload or {"findings": []}
        self.error = error
        self.calls = 0

    async def extract(self, messages, project_type):
        self.calls += 1
        if self.error:
            raise self.error
        return parse_result(self.payload), len(self.payload.get("findings", []))


def run(provider, use_llm=True, text=CONVO):
    req = AnalyzeRequest(conversation={"raw_text": text}, use_llm=use_llm)
    return asyncio.run(run_analysis(req, get_lexicon(), provider, llm_configured=provider is not None))


def test_rules_only_never_calls_provider():
    p = FakeProvider()
    r = run(p, use_llm=False)
    assert p.calls == 0
    assert r.analysis_mode.value == "rules_only" and r.llm.attempted is False
    assert r.llm.fallback_reason == "disabled_by_request"


def test_no_provider_is_rules_only():
    r = run(None)
    assert r.analysis_mode.value == "rules_only" and r.llm.configured is False and r.llm.fallback_reason is None


def test_llm_success_verbatim_quotes_accepted_but_not_auto_confirmed_vague():
    p = FakeProvider({"findings": [
        {"type": "feature", "status": "confirmed", "title": "Photo gallery page", "quotes": [{"message_id": "m1", "quote": "Budget is 30k"}]},
        {"type": "feature", "status": "confirmed", "title": "Chatbot", "quotes": [{"message_id": "m1", "quote": "We want a chatbot"}]},
        {"type": "vague_term", "status": "confirmed", "title": "Nice", "quotes": [{"message_id": "m1", "quote": "website"}]},
    ]})
    r = run(p)
    assert r.analysis_mode.value == "llm_enhanced" and r.llm.succeeded and r.llm.model == "fake-model"
    titles = {f.title: f for f in r.findings}
    assert "Chatbot" not in titles  # non-verbatim quote -> rejected (V1)
    assert r.llm.rejected >= 1
    assert all(f.status.value != "confirmed" for f in r.findings if f.type.value == "vague_term")


def test_llm_conflict_without_slot_evidence_is_downgraded():
    p = FakeProvider({"findings": [{"type": "conflict", "status": "conflict", "title": "Scope conflict",
                                    "quotes": [{"message_id": "m1", "quote": "We need a website"}, {"message_id": "m1", "quote": "Budget is 30k"}]}]})
    r = run(p)
    assert not [f for f in r.findings if f.status.value == "conflict"]


def test_llm_missing_decision_has_no_fabricated_quote():
    p = FakeProvider({"findings": [{"type": "missing_decision", "status": "missing", "title": "Analytics tool", "quotes": []}]})
    r = run(p)
    f = next(f for f in r.findings if f.title == "Not stated: Analytics tool")
    assert f.evidence_ids == [] and f.status.value == "missing"


@pytest.mark.parametrize("reason", ["timeout", "rate_limited", "invalid_api_key", "malformed_response", "provider_error"])
def test_each_failure_falls_back_to_rules(reason):
    r = run(FakeProvider(error=LLMError(reason)))
    assert r.analysis_mode.value == "rules_fallback" and r.llm.fallback_reason == reason
    assert any(f.title == "Website" for f in r.findings)


def test_unexpected_exception_falls_back():
    r = run(FakeProvider(error=RuntimeError("boom")))
    assert r.analysis_mode.value == "rules_fallback" and r.llm.fallback_reason == "provider_error"


def test_missing_api_key_reports_fallback():
    s = Settings(llm_api_key=None, llm_base_url="https://llm.example.com/v1", llm_model="m")
    c = choose_provider(s)
    assert c.provider is None and c.configured and c.unavailable_reason == "missing_api_key"
    s2 = Settings(llm_api_key=None, llm_base_url=None, llm_model=None)
    assert choose_provider(s2).configured is False


def _provider(handler):
    return OpenAICompatibleProvider("k", "https://llm.example.com/v1", "m", timeout=1, max_retries=1,
                                    transport=httpx.MockTransport(handler))


def _msgs():
    from app.engines.parser import parse_conversation
    from app.schemas.analysis import ConversationInput

    return parse_conversation(ConversationInput(raw_text=CONVO), get_lexicon())[0]


@pytest.mark.parametrize("status,reason", [(401, "invalid_api_key"), (429, "rate_limited"), (500, "provider_error"), (400, "provider_error")])
def test_openai_provider_http_errors(status, reason):
    p = _provider(lambda req: httpx.Response(status, json={}))
    with pytest.raises(LLMError) as e:
        asyncio.run(p.extract(_msgs(), ProjectType.other))
    assert e.value.reason == reason


def test_openai_provider_timeout_and_malformed():
    def timeout(req):
        raise httpx.ReadTimeout("slow", request=req)

    with pytest.raises(LLMError) as e:
        asyncio.run(_provider(timeout).extract(_msgs(), ProjectType.other))
    assert e.value.reason == "timeout"
    bad = _provider(lambda req: httpx.Response(200, json={"choices": [{"message": {"content": "not json"}}]}))
    with pytest.raises(LLMError) as e:
        asyncio.run(bad.extract(_msgs(), ProjectType.other))
    assert e.value.reason == "malformed_response"


def test_openai_provider_success_sends_config_and_parses_fenced_json():
    seen = {}

    def ok(req):
        seen["auth"] = req.headers["authorization"]
        seen["body"] = json.loads(req.content)
        content = "```json\n" + json.dumps({"findings": [{"type": "feature", "status": "confirmed", "title": "Gallery",
                                                          "quotes": [{"message_id": "m1", "quote": "gallery"}]}, {"bad": 1}]}) + "\n```"
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    result, raw = asyncio.run(_provider(ok).extract(_msgs(), ProjectType.other))
    assert seen["auth"] == "Bearer k" and seen["body"]["model"] == "m"
    assert raw == 2 and len(result.findings) == 1
