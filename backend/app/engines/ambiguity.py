"""Stage 4: missing-decision detection.

A missing decision is never presented as a client statement: it carries no
evidence, status `missing`, and an explanation of what is absent.
"""

from __future__ import annotations

from collections.abc import Callable

from app.engines.lexicon import Lexicon
from app.schemas.analysis import Finding, Message
from app.schemas.enums import FindingSource, FindingStatus, FindingType, Polarity, ProjectType, Severity

Pred = Callable[[Finding], bool]

MODELED_SLOTS: dict[str, Pred] = {
    "budget": lambda f: f.slot == "budget" or (f.type == FindingType.vague_term and f.value == "affordable"),
    "deadline": lambda f: f.slot == "deadline" or (f.type == FindingType.vague_term and f.value == "soon"),
    "page_scope": lambda f: f.slot == "page_scope",
    "platform": lambda f: f.slot == "platform",
    "content_owner": lambda f: f.slot in ("responsibility:content", "responsibility:photos", "responsibility:product data"),
    "hosting_domain": lambda f: f.slot in ("responsibility:hosting", "responsibility:domain") or f.title in ("Hosting", "Domain"),
    "payment_gateway": lambda f: f.title in ("Payment integration", "Cash on delivery"),
    "auth_method": lambda f: f.title == "Login / user accounts",
    "admin_needs": lambda f: f.title in ("Admin panel", "Dashboard"),
    "shipping": lambda f: f.title == "Delivery / shipping",
    "store_publishing": lambda f: f.slot == "responsibility:app store accounts",
}

# Deliverables imply decisions regardless of the selected project type.
IMPLIED_SLOTS = {
    "Online store": ["payment_gateway", "catalog_size", "shipping"],
    "Mobile app": ["platform", "store_publishing"],
    "Website": ["hosting_domain", "page_scope"],
    "Web application": ["user_roles", "hosting_domain"],
    "Logo": ["deliverable_formats", "revisions"],
    "Brand identity": ["deliverable_formats", "revisions"],
}


def required_slots(project_type: ProjectType, findings: list[Finding], lex: Lexicon) -> list[str]:
    slots = list(lex.project_types.get(project_type.value, lex.project_types["other"])["slots"])
    for f in findings:
        if f.type == FindingType.deliverable and f.polarity == Polarity.include:
            for s in IMPLIED_SLOTS.get(f.title, []):
                if s not in slots:
                    slots.append(s)
    return slots


def detect_missing(project_type: ProjectType, findings: list[Finding], messages: list[Message], lex: Lexicon) -> list[Finding]:
    out: list[Finding] = []
    for sid in required_slots(project_type, findings, lex):
        slot = lex.slots.get(sid)
        if slot is None:
            continue
        if sid in MODELED_SLOTS:
            if any(MODELED_SLOTS[sid](f) for f in findings):
                continue
            mentioned = [m.id for m in messages if any(p.search(m.text) for p in slot.detect)]
            note = f" It is mentioned in {', '.join(mentioned)} but no decision is stated." if mentioned else ""
        else:
            if any(p.search(m.text) for m in messages for p in slot.detect):
                continue
            note = ""
        out.append(Finding(
            id="", type=FindingType.missing_decision, status=FindingStatus.missing, severity=Severity(slot.severity),
            title=f"Not stated: {slot.label}", statement="", category=sid, slot=sid, value=None,
            rationale=f"The conversation does not state a decision about {slot.label.lower()}.{note}",
            source=FindingSource.rules,
        ))
    return out
