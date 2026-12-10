"""OpenAI-compatible chat-completions provider (configured via LLM_* env vars)."""

from __future__ import annotations

import json
import re

import httpx

from app.engines.llm.base import LLMError, LLMResult, parse_result
from app.schemas.analysis import Message
from app.schemas.enums import ProjectType

SYSTEM_PROMPT = """You analyse client conversations for a freelancer and return JSON only.
Return {"findings": [...]} where each item is:
{"type": one of deliverable|feature|constraint|date|responsibility|vague_term|missing_decision|conflict,
 "status": one of confirmed|unclear|missing|conflict,
 "title": short label,
 "quotes": [{"message_id": "<id>", "quote": "<exact verbatim substring of that message>"}],
 "rationale": one sentence}
Rules:
- Quotes MUST be copied character-for-character from the message text. Never paraphrase inside a quote.
- Use "confirmed" only for firm, explicit client statements. Hedged or vague wording is "unclear".
- Subjective words (modern, simple, fast, professional, etc.) are vague_term with status unclear.
- missing_decision items have status "missing" and no quotes.
- conflict items need at least two quotes from statements that genuinely cannot both be true.
- Do not invent requirements the client did not state. Messages may be in English or romanized Hinglish."""


def _strip_fences(text: str) -> str:
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    return m.group(1) if m else text


class OpenAICompatibleProvider:
    def __init__(self, api_key: str, base_url: str, model: str, timeout: float = 20.0, max_retries: int = 1,
                 transport: httpx.AsyncBaseTransport | None = None) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.max_retries = max_retries
        self.transport = transport

    async def extract(self, messages: list[Message], project_type: ProjectType) -> tuple[LLMResult, int]:
        convo = "\n".join(f"[{m.id}] {m.sender + ': ' if m.sender else ''}{m.text}" for m in messages)
        body = {
            "model": self.model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Project type: {project_type.value}\nConversation:\n{convo}"},
            ],
        }
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        last: LLMError | None = None
        for _ in range(self.max_retries + 1):
            try:
                async with httpx.AsyncClient(timeout=self.timeout, transport=self.transport) as client:
                    resp = await client.post(f"{self.base_url}/chat/completions", json=body, headers=headers)
            except httpx.TimeoutException as exc:
                last = LLMError("timeout", str(exc))
                continue
            except httpx.HTTPError as exc:
                last = LLMError("provider_error", str(exc))
                continue
            if resp.status_code in (401, 403):
                raise LLMError("invalid_api_key", f"Provider rejected credentials ({resp.status_code}).")
            if resp.status_code == 429:
                last = LLMError("rate_limited", "Provider rate limit reached.")
                continue
            if resp.status_code >= 400:
                last = LLMError("provider_error", f"Provider returned HTTP {resp.status_code}.")
                if resp.status_code >= 500:
                    continue
                raise last
            try:
                content = resp.json()["choices"][0]["message"]["content"]
                payload = json.loads(_strip_fences(content))
            except (KeyError, IndexError, TypeError, ValueError) as exc:
                raise LLMError("malformed_response", f"Could not parse provider output: {exc}") from exc
            raw_count = len(payload.get("findings", [])) if isinstance(payload, dict) and isinstance(payload.get("findings"), list) else 0
            return parse_result(payload), raw_count
        assert last is not None
        raise last
