"""Provider-neutral LLM interface. The LLM only *proposes* findings."""

from __future__ import annotations

from typing import Protocol

from pydantic import BaseModel, Field, ValidationError

from app.schemas.analysis import Message
from app.schemas.enums import FindingStatus, FindingType, ProjectType


class LLMError(Exception):
    """Raised by providers. `reason` is one of the documented fallback reasons."""

    def __init__(self, reason: str, message: str = "") -> None:
        super().__init__(message or reason)
        self.reason = reason


class LLMQuote(BaseModel):
    message_id: str | None = None
    quote: str = Field(min_length=1, max_length=2000)


class LLMCandidate(BaseModel):
    type: FindingType
    status: FindingStatus
    title: str = Field(min_length=1, max_length=300)
    quotes: list[LLMQuote] = Field(default_factory=list, max_length=5)
    rationale: str = Field(default="", max_length=1000)


class LLMResult(BaseModel):
    findings: list[LLMCandidate] = Field(default_factory=list, max_length=100)


def parse_result(payload: object) -> LLMResult:
    """Validate structured output; items that fail validation are dropped individually."""
    if not isinstance(payload, dict) or not isinstance(payload.get("findings"), list):
        raise LLMError("malformed_response", "Response JSON has no 'findings' list.")
    good = []
    for item in payload["findings"][:100]:
        try:
            good.append(LLMCandidate.model_validate(item))
        except ValidationError:
            continue
    return LLMResult(findings=good)


class LLMProvider(Protocol):
    model: str

    async def extract(self, messages: list[Message], project_type: ProjectType) -> tuple[LLMResult, int]:
        """Return (validated result, number of raw items proposed)."""
        ...
