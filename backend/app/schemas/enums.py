"""Approved enumerations shared by the engine, API schemas and persistence layer."""

from enum import StrEnum


class FindingStatus(StrEnum):
    confirmed = "confirmed"
    unclear = "unclear"
    missing = "missing"
    conflict = "conflict"


class FindingType(StrEnum):
    deliverable = "deliverable"
    feature = "feature"
    constraint = "constraint"
    date = "date"
    responsibility = "responsibility"
    vague_term = "vague_term"
    missing_decision = "missing_decision"
    conflict = "conflict"


class ReviewState(StrEnum):
    pending = "pending"
    accepted = "accepted"
    edited = "edited"
    rejected = "rejected"
    added_by_user = "added_by_user"


class Severity(StrEnum):
    """high: blocks scoping, pricing or scheduling. medium: changes design or
    implementation effort. low: useful detail that can be settled later."""

    high = "high"
    medium = "medium"
    low = "low"


class Priority(StrEnum):
    """P1: ask before quoting. P2: ask before build starts. P3: can be deferred."""

    p1 = "P1"
    p2 = "P2"
    p3 = "P3"


class Polarity(StrEnum):
    include = "include"
    exclude = "exclude"


class FindingSource(StrEnum):
    rules = "rules"
    llm = "llm"
    user = "user"


class AnalysisMode(StrEnum):
    rules_only = "rules_only"
    llm_enhanced = "llm_enhanced"
    rules_fallback = "rules_fallback"


class Tone(StrEnum):
    formal = "formal"
    short = "short"


class Language(StrEnum):
    auto = "auto"
    en = "en"
    hinglish = "hinglish"


class ProjectType(StrEnum):
    website = "website"
    ecommerce = "ecommerce"
    mobile_app = "mobile_app"
    web_app = "web_app"
    branding_design = "branding_design"
    marketing = "marketing"
    other = "other"


class VerificationResult(StrEnum):
    passed = "pass"
    failed = "fail"
    not_applicable = "not_applicable"


class ReviewAction(StrEnum):
    accept = "accept"
    edit = "edit"
    reject = "reject"
    relabel = "relabel"
    reset = "reset"


class MemberRole(StrEnum):
    owner = "owner"
    editor = "editor"
    viewer = "viewer"


class WebhookEvent(StrEnum):
    analysis_completed = "analysis.completed"
    finding_reviewed = "finding.reviewed"
    conflict_resolved = "conflict.resolved"
    brief_generated = "brief.generated"
    version_created = "version.created"
    webhook_test = "webhook.test"


SEVERITY_TO_PRIORITY = {Severity.high: Priority.p1, Severity.medium: Priority.p2, Severity.low: Priority.p3}
