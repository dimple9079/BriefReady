"""Schemas for accounts and the persistent project workspace (stage 8)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import EmailStr, Field, HttpUrl, model_validator

from app.schemas.analysis import (
    AnalyzeResponse,
    Coverage,
    Finding,
    Message,
    MessageInput,
    Question,
    StrictModel,
)
from app.schemas.brief import Brief
from app.schemas.enums import (
    FindingStatus,
    FindingType,
    Language,
    MemberRole,
    Polarity,
    Priority,
    ProjectType,
    ReviewAction,
    Severity,
    Tone,
    WebhookEvent,
)

# ------------------------------------------------------------------ auth


class RegisterRequest(StrictModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=1, max_length=120)


class LoginRequest(StrictModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserOut(StrictModel):
    id: str
    email: str
    display_name: str
    is_demo: bool
    created_at: datetime


class TokenResponse(StrictModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    user: UserOut
    demo_project_id: str | None = None


# ------------------------------------------------------------------ projects


class ProjectCreate(StrictModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    project_type: ProjectType = ProjectType.other
    language: Language = Language.auto
    tone: Tone = Tone.formal
    raw_text: str | None = Field(default=None, description="Optional conversation to store immediately.")
    messages: list[MessageInput] | None = None


class ProjectUpdate(StrictModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    project_type: ProjectType | None = None
    language: Language | None = None
    tone: Tone | None = None


class ProjectOut(StrictModel):
    id: str
    name: str
    description: str | None
    project_type: ProjectType
    language: Language
    tone: Tone
    owner_id: str
    role: MemberRole
    message_count: int
    has_analysis: bool
    resolution_percent: float | None = None
    latest_version: int | None = None
    created_at: datetime
    updated_at: datetime


class ProjectList(StrictModel):
    items: list[ProjectOut]
    total: int


class ConversationReplace(StrictModel):
    raw_text: str | None = None
    messages: list[MessageInput] | None = None

    @model_validator(mode="after")
    def _one(self) -> ConversationReplace:
        if (self.raw_text is None) == (self.messages is None):
            raise ValueError("Provide exactly one of 'raw_text' or 'messages'.")
        return self


class MessagesAppend(StrictModel):
    messages: list[MessageInput] = Field(min_length=1)


class ConversationOut(StrictModel):
    project_id: str
    input_format: str | None
    messages: list[Message]


class ProjectAnalyzeRequest(StrictModel):
    use_llm: bool = True
    tone: Tone | None = None
    create_version: bool = True
    preserve_review: bool = Field(default=True, description="Carry review decisions, conflict resolutions, user-added findings, "
                                  "answered questions and checklist ticks over from the previous analysis when the same evidence still exists.")


class ProjectAnalysisOut(StrictModel):
    analysis_id: str
    project_id: str
    carried_over_reviews: int = Field(default=0, description="Review decisions carried over from the previous analysis.")
    analysis: AnalyzeResponse = Field(description="Analysis with current review state applied.")


# ------------------------------------------------------------------ review


class FindingReview(StrictModel):
    action: ReviewAction
    title: str | None = Field(default=None, min_length=1, max_length=500)
    statement: str | None = Field(default=None, max_length=4000)
    status: FindingStatus | None = None
    type: FindingType | None = None
    severity: Severity | None = None
    note: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def _shape(self) -> FindingReview:
        if self.action == ReviewAction.edit and not (self.title or self.statement is not None or self.severity or self.type or self.status):
            raise ValueError("edit requires at least one of title, statement, severity, type or status.")
        if self.action == ReviewAction.relabel and not (self.status or self.type):
            raise ValueError("relabel requires status and/or type.")
        return self


class FindingCreate(StrictModel):
    type: FindingType
    status: FindingStatus = FindingStatus.confirmed
    title: str = Field(min_length=1, max_length=500)
    statement: str = Field(default="", max_length=4000)
    severity: Severity = Severity.medium
    polarity: Polarity = Polarity.include
    evidence_message_id: str | None = Field(default=None, description="Optionally anchor to client wording.")
    evidence_quote: str | None = Field(default=None, max_length=2000, description="Must be a verbatim substring of the message.")
    note: str | None = Field(default=None, max_length=2000)


class ConflictResolveRequest(StrictModel):
    chosen_evidence_id: str | None = None
    resolution_text: str | None = Field(default=None, min_length=1, max_length=2000)
    note: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def _one(self) -> ConflictResolveRequest:
        if not (self.chosen_evidence_id or self.resolution_text):
            raise ValueError("Provide chosen_evidence_id or resolution_text.")
        return self


class FindingList(StrictModel):
    items: list[Finding]
    coverage: Coverage


class FindingMutationOut(StrictModel):
    finding: Finding
    coverage: Coverage


class QuestionUpdate(StrictModel):
    answered: bool | None = None
    answer: str | None = Field(default=None, max_length=4000)
    dismissed: bool | None = None
    priority: Priority | None = None
    text_formal: str | None = Field(default=None, min_length=1, max_length=2000)
    text_short: str | None = Field(default=None, min_length=1, max_length=1000)


class QuestionList(StrictModel):
    items: list[Question]
    tone: Tone


class ChecklistItemOut(StrictModel):
    id: str
    label: str
    finding_id: str | None
    done: bool
    added_by_user: bool
    position: int


class ChecklistCreate(StrictModel):
    label: str = Field(min_length=1, max_length=300)


class ChecklistUpdate(StrictModel):
    done: bool | None = None
    label: str | None = Field(default=None, min_length=1, max_length=300)


class ChecklistOut(StrictModel):
    items: list[ChecklistItemOut]
    done: int
    total: int


class ProjectBriefRequest(StrictModel):
    tone: Tone | None = None
    include_markdown: bool = True


# ------------------------------------------------------------------ versions


class VersionCreate(StrictModel):
    label: str | None = Field(default=None, max_length=200)


class VersionOut(StrictModel):
    id: str
    number: int
    label: str
    created_by: str | None
    created_at: datetime
    resolution_percent: float
    finding_count: int


class VersionDetail(VersionOut):
    snapshot: dict[str, Any]


class FindingChange(StrictModel):
    key: str
    title: str
    type: FindingType
    from_finding_id: str | None = None
    to_finding_id: str | None = None
    changes: dict[str, list[Any]] = Field(default_factory=dict, description="field -> [old, new]")


class VersionCompare(StrictModel):
    from_version: int
    to_version: int
    added: list[FindingChange]
    removed: list[FindingChange]
    changed: list[FindingChange]
    unchanged: int
    messages_added: int
    messages_removed: int
    coverage_from: float
    coverage_to: float
    coverage_delta: float


# ------------------------------------------------------------------ collaboration & sharing


class MemberAdd(StrictModel):
    email: EmailStr
    role: MemberRole = MemberRole.viewer


class MemberUpdate(StrictModel):
    role: MemberRole


class MemberOut(StrictModel):
    user_id: str
    email: str
    display_name: str
    role: MemberRole
    added_at: datetime


class ShareLinkCreate(StrictModel):
    expires_in_days: int | None = Field(default=None, ge=1, le=365)


class ShareLinkOut(StrictModel):
    id: str
    token_prefix: str
    url_path: str | None = Field(default=None, description="Only returned at creation: /api/v1/shared/{token}.")
    token: str | None = Field(default=None, description="Only returned at creation; store it securely.")
    expires_at: datetime | None
    revoked: bool
    access_count: int
    created_at: datetime


class SharedProjectOut(StrictModel):
    project: dict[str, Any]
    messages: list[Message]
    findings: list[Finding]
    questions: list[Question]
    checklist: list[ChecklistItemOut]
    coverage: Coverage | None
    brief: Brief | None
    read_only: bool = True


# ------------------------------------------------------------------ webhooks


class WebhookCreate(StrictModel):
    url: HttpUrl
    events: list[WebhookEvent] = Field(min_length=1)
    description: str | None = Field(default=None, max_length=300)
    active: bool = True


class WebhookUpdate(StrictModel):
    url: HttpUrl | None = None
    events: list[WebhookEvent] | None = Field(default=None, min_length=1)
    description: str | None = Field(default=None, max_length=300)
    active: bool | None = None


class WebhookOut(StrictModel):
    id: str
    url: str
    events: list[WebhookEvent]
    description: str | None
    active: bool
    secret: str | None = Field(default=None, description="Signing secret; returned in full only at creation.")
    secret_hint: str
    created_at: datetime


class WebhookDeliveryOut(StrictModel):
    id: str
    event: str
    attempts: int
    success: bool
    status_code: int | None
    error: str | None
    created_at: datetime
