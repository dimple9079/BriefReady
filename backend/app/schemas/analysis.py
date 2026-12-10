"""Schemas for the stateless core workflow (stages 1-7).

These models are the single representation of an analysis. The same models are
returned by POST /api/v1/analyze, accepted back by POST /api/v1/briefs/generate
(as a reviewed snapshot) and stored as JSON by the persistent workspace.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.config import get_settings
from app.schemas.enums import (
    AnalysisMode,
    FindingSource,
    FindingStatus,
    FindingType,
    Language,
    Polarity,
    Priority,
    ProjectType,
    ReviewState,
    Severity,
    Tone,
    VerificationResult,
)

MESSAGE_ID_PATTERN = r"^[A-Za-z0-9_\-]{1,64}$"


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", use_enum_values=False)


# --------------------------------------------------------------------------- input


class MessageInput(StrictModel):
    id: str | None = Field(default=None, pattern=MESSAGE_ID_PATTERN, description="Optional client-supplied message ID. Generated as m1..mN when omitted.")
    sender: str | None = Field(default=None, max_length=120)
    timestamp: str | None = Field(default=None, max_length=64, description="Timestamp exactly as supplied; never reformatted.")
    text: str = Field(min_length=1)


class ConversationInput(StrictModel):
    """Provide either `raw_text` (a pasted chat/email, parsed into messages) or `messages`."""

    raw_text: str | None = Field(default=None, description="Pasted conversation. WhatsApp exports, numbered messages, 'Name: text' lines and blank-line separated blocks are recognised.")
    messages: list[MessageInput] | None = None

    @model_validator(mode="after")
    def _exactly_one(self) -> ConversationInput:
        s = get_settings()
        if (self.raw_text is None) == (self.messages is None):
            raise ValueError("Provide exactly one of 'raw_text' or 'messages'.")
        if self.raw_text is not None:
            if not self.raw_text.strip():
                raise ValueError("'raw_text' must not be empty.")
            if len(self.raw_text) > s.max_conversation_chars:
                raise ValueError(f"'raw_text' exceeds {s.max_conversation_chars} characters.")
        if self.messages is not None:
            if not self.messages:
                raise ValueError("'messages' must contain at least one message.")
            if len(self.messages) > s.max_messages:
                raise ValueError(f"At most {s.max_messages} messages are allowed.")
            total = 0
            ids: set[str] = set()
            for m in self.messages:
                if not m.text.strip():
                    raise ValueError("Message text must not be blank.")
                if len(m.text) > s.max_message_chars:
                    raise ValueError(f"A message exceeds {s.max_message_chars} characters.")
                total += len(m.text)
                if m.id:
                    if m.id in ids:
                        raise ValueError(f"Duplicate message id '{m.id}'.")
                    ids.add(m.id)
            if total > s.max_conversation_chars:
                raise ValueError(f"Conversation exceeds {s.max_conversation_chars} characters in total.")
        return self


class AnalyzeRequest(StrictModel):
    conversation: ConversationInput
    project_type: ProjectType = ProjectType.other
    language: Language = Language.auto
    tone: Tone = Tone.formal
    use_llm: bool = Field(default=True, description="Allow the optional LLM enhancement when the server has one configured. false guarantees no conversation content leaves the server.")
    project_name: str | None = Field(default=None, max_length=200)


# --------------------------------------------------------------------------- core records


class Message(StrictModel):
    id: str
    index: int = Field(ge=0, description="Zero-based position in the original order.")
    sender: str | None = None
    timestamp: str | None = None
    text: str = Field(description="Original message text, preserved exactly.")
    raw_start: int | None = Field(default=None, description="Offset of `text` inside the submitted raw_text, when parsed from raw_text.")
    raw_end: int | None = None
    language: str = "en"


class Evidence(StrictModel):
    id: str = Field(description="Evidence identifier (E1..En). Not related to V1-V6 stage names.")
    message_id: str
    quote: str = Field(description="Exact substring of the message text.")
    start: int = Field(ge=0, description="Start offset of the quote inside the message text.")
    end: int = Field(ge=0)


class StageCheck(StrictModel):
    result: VerificationResult = VerificationResult.not_applicable
    detail: str = ""


class FindingVerification(StrictModel):
    V1: StageCheck = Field(default_factory=StageCheck, description="Source-span verification")
    V2: StageCheck = Field(default_factory=StageCheck, description="Semantic support verification")
    V3: StageCheck = Field(default_factory=StageCheck, description="Status verification")
    V4: StageCheck = Field(default_factory=StageCheck, description="Unsupported inference verification")
    V5: StageCheck = Field(default_factory=StageCheck, description="Conflict verification")
    adjustments: list[str] = Field(default_factory=list, description="Status changes applied by verification, e.g. 'confirmed->unclear (V3: hedged)'.")

    def all_passed(self) -> bool:
        return all(getattr(self, s).result != VerificationResult.failed for s in ("V1", "V2", "V3", "V4", "V5"))


class ConflictSide(StrictModel):
    evidence_id: str
    message_id: str
    value: str


class ConflictDetail(StrictModel):
    slot: str | None = None
    sides: list[ConflictSide] = Field(default_factory=list)
    suggested_evidence_id: str | None = Field(default=None, description="Latest/superseding statement, offered as a suggestion only.")


class ConflictResolution(StrictModel):
    chosen_evidence_id: str | None = None
    resolution_text: str | None = Field(default=None, max_length=2000)
    note: str | None = Field(default=None, max_length=2000)
    resolved_by: str | None = None
    resolved_at: datetime | None = None


class FindingOriginal(StrictModel):
    type: FindingType
    status: FindingStatus
    title: str
    statement: str


class Finding(StrictModel):
    id: str
    type: FindingType
    status: FindingStatus
    severity: Severity = Severity.medium
    title: str = Field(max_length=500)
    statement: str = Field(default="", max_length=4000, description="Client wording or reviewer wording for the finding.")
    category: str | None = Field(default=None, description="Sub-category, e.g. 'technical', 'budget', 'page_count', 'integration'.")
    slot: str | None = Field(default=None, description="Decision slot this finding addresses, e.g. 'budget'.")
    value: str | None = Field(default=None, description="Machine-normalised value used for conflict checks.")
    polarity: Polarity = Polarity.include
    evidence_ids: list[str] = Field(default_factory=list)
    matched_terms: list[str] = Field(default_factory=list, description="Exact surface terms that triggered the finding.")
    rationale: str = ""
    source: FindingSource = FindingSource.rules
    verification: FindingVerification = Field(default_factory=FindingVerification)
    brief_eligible: bool = Field(default=False, description="Preview of the V6 gate for this finding.")
    conflict: ConflictDetail | None = None
    related_finding_ids: list[str] = Field(default_factory=list)
    # Stage 6 review fields
    review_state: ReviewState = ReviewState.pending
    original: FindingOriginal | None = Field(default=None, description="The extracted finding before the first reviewer change.")
    reviewer_note: str | None = Field(default=None, max_length=2000)
    resolution: ConflictResolution | None = None
    reviewed_by: str | None = None
    reviewed_at: datetime | None = None


class Question(StrictModel):
    id: str
    finding_ids: list[str]
    priority: Priority
    category: str
    text: str = Field(description="Question text in the requested tone.")
    text_formal: str
    text_short: str
    answered: bool = False
    answer: str | None = Field(default=None, max_length=4000)
    dismissed: bool = False


class StageSummary(StrictModel):
    stage: str
    name: str
    passed: int = 0
    failed: int = 0
    not_applicable: int = 0


class VerificationReport(StrictModel):
    stages: list[StageSummary]
    adjustments: int = 0
    discarded_candidates: int = Field(default=0, description="Candidates (mostly LLM) dropped because they failed V1/V2/V4.")
    brief_eligible: int = 0


class Coverage(StrictModel):
    """Resolution Coverage Meter."""

    total_findings: int
    needs_resolution: int
    resolved: int
    resolution_percent: float
    reviewed: int
    review_percent: float
    by_status: dict[str, int]
    by_review_state: dict[str, int]
    open_questions: int


class LLMStatus(StrictModel):
    configured: bool
    attempted: bool
    succeeded: bool
    model: str | None = None
    fallback_reason: str | None = Field(default=None, description="missing_api_key | invalid_api_key | timeout | rate_limited | malformed_response | provider_error | disabled_by_request")
    proposed: int = 0
    accepted: int = 0
    rejected: int = 0


class AnalyzeResponse(StrictModel):
    schema_version: str = "1.0"
    analysis_id: str
    created_at: datetime
    analysis_mode: AnalysisMode
    llm: LLMStatus
    project_type: ProjectType
    project_name: str | None = None
    language_requested: Language
    language_detected: str
    tone: Tone
    messages: list[Message]
    evidence: list[Evidence]
    findings: list[Finding]
    questions: list[Question]
    not_stated: list[str]
    verification: VerificationReport
    coverage: Coverage
    warnings: list[str] = Field(default_factory=list)


# --------------------------------------------------------------------------- review snapshot


class AnalysisSnapshot(StrictModel):
    """Everything needed to generate a brief without any database lookup.

    A full `AnalyzeResponse` may be sent as-is: response-only fields (llm, verification,
    coverage, warnings, ...) are ignored because they are recomputed server-side.
    Nested items (messages, evidence, findings, questions) remain strictly validated."""

    model_config = ConfigDict(extra="ignore", use_enum_values=False)

    analysis_id: str | None = None
    analysis_mode: AnalysisMode = AnalysisMode.rules_only
    project_type: ProjectType = ProjectType.other
    project_name: str | None = None
    messages: list[Message] = Field(min_length=1)
    evidence: list[Evidence] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    questions: list[Question] = Field(default_factory=list)

    @field_validator("findings")
    @classmethod
    def _limit_findings(cls, v: list[Finding]) -> list[Finding]:
        if len(v) > get_settings().max_findings:
            raise ValueError("Too many findings in snapshot.")
        return v

    @classmethod
    def from_analysis(cls, a: AnalyzeResponse) -> AnalysisSnapshot:
        return cls(
            analysis_id=a.analysis_id, analysis_mode=a.analysis_mode, project_type=a.project_type,
            project_name=a.project_name, messages=a.messages, evidence=a.evidence,
            findings=a.findings, questions=a.questions,
        )


def dump(model: BaseModel) -> dict[str, Any]:
    return model.model_dump(mode="json")
