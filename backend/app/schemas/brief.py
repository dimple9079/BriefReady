"""Schemas for stage 7 (verified brief) and exports."""

from __future__ import annotations

from datetime import datetime

from pydantic import Field

from app.schemas.analysis import AnalysisSnapshot, Coverage, Question, StrictModel
from app.schemas.enums import AnalysisMode, FindingStatus, FindingType, ProjectType, ReviewState, Tone


class BriefGenerateRequest(StrictModel):
    analysis: AnalysisSnapshot
    tone: Tone = Tone.formal
    include_markdown: bool = True


class EvidenceRef(StrictModel):
    evidence_id: str
    message_id: str
    quote: str


class BriefItem(StrictModel):
    finding_id: str
    type: FindingType
    title: str
    statement: str
    category: str | None = None
    evidence: list[EvidenceRef] = Field(default_factory=list)
    review_state: ReviewState
    confirmed_by: str = Field(description="'client' (verbatim client wording) or 'reviewer' (relabelled, edited, added or resolved by the reviewer).")


class ExcludedItem(StrictModel):
    finding_id: str
    title: str
    type: FindingType
    status: FindingStatus
    reason: str


class ChecklistEntry(StrictModel):
    id: str
    label: str
    finding_id: str | None = None
    done: bool = False


class ConfirmedRequirements(StrictModel):
    deliverables: list[BriefItem] = Field(default_factory=list)
    features: list[BriefItem] = Field(default_factory=list)
    constraints: list[BriefItem] = Field(default_factory=list)
    dates: list[BriefItem] = Field(default_factory=list)
    responsibilities: list[BriefItem] = Field(default_factory=list)


class GateReport(StrictModel):
    stage: str = "V6"
    name: str = "Final brief gate"
    status: str = Field(description="'passed' or 'passed_with_exclusions'. Content that fails verification is excluded, never shown as confirmed.")
    included: int
    excluded: int
    integrity_failures: int = Field(description="Findings whose evidence no longer matches the source messages (V1).")
    ready_to_send: bool = Field(description="True when no conflicts remain unresolved and no P1 question is open.")
    blockers: list[str] = Field(default_factory=list)


class Brief(StrictModel):
    schema_version: str = "1.0"
    project_name: str | None
    project_type: ProjectType
    analysis_mode: AnalysisMode
    generated_at: datetime
    tone: Tone
    overview: str
    confirmed_requirements: ConfirmedRequirements
    deliverables_checklist: list[ChecklistEntry]
    not_stated: list[str]
    unresolved_decisions: list[ExcludedItem]
    exclusions: list[BriefItem] = Field(description="Items the client explicitly said are NOT required (confirmed exclusions).")
    unconfirmed: list[ExcludedItem] = Field(description="Information held back from confirmed sections, with the reason.")
    client_questions: list[Question]
    coverage: Coverage
    gate: GateReport


class BriefResponse(StrictModel):
    brief: Brief
    markdown: str | None = None


class ExportRequest(BriefGenerateRequest):
    filename: str | None = Field(default=None, max_length=120, pattern=r"^[A-Za-z0-9 _\-.]+$")


