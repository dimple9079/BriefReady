"""Stage 7: verified, confirmed-only brief generation (pure function, no DB)."""

from __future__ import annotations

from datetime import UTC, datetime

from app.engines.coverage import compute_coverage
from app.engines.lexicon import Lexicon
from app.engines.questions import PRIORITY_ORDER, retone
from app.engines.verification import gate_reason, reverify
from app.schemas.analysis import AnalysisSnapshot, Finding
from app.schemas.brief import (
    Brief,
    BriefItem,
    ChecklistEntry,
    ConfirmedRequirements,
    EvidenceRef,
    ExcludedItem,
    GateReport,
)
from app.schemas.enums import FindingStatus, FindingType, Polarity, Priority, ReviewState, Tone, VerificationResult

SECTION = {FindingType.deliverable: "deliverables", FindingType.feature: "features", FindingType.constraint: "constraints",
           FindingType.date: "dates", FindingType.responsibility: "responsibilities"}
SLOT_TYPE = {"budget": FindingType.constraint, "stack": FindingType.constraint, "platform": FindingType.constraint,
             "page_scope": FindingType.constraint, "deadline": FindingType.date}
PROJECT_LABELS = {"website": "website", "ecommerce": "e-commerce", "mobile_app": "mobile app", "web_app": "web application",
                  "branding_design": "branding / design", "marketing": "marketing", "other": "general"}


def _item(f: Finding, snap_ev: dict, by_reviewer: bool) -> BriefItem:
    refs = [EvidenceRef(evidence_id=e, message_id=snap_ev[e].message_id, quote=snap_ev[e].quote) for e in f.evidence_ids if e in snap_ev]
    return BriefItem(finding_id=f.id, type=f.type, title=f.title, statement=f.statement, category=f.category, evidence=refs,
                     review_state=f.review_state, confirmed_by="reviewer" if by_reviewer else "client")


def _confirmed_by_reviewer(f: Finding) -> bool:
    return (f.review_state in (ReviewState.edited, ReviewState.added_by_user)
            or (f.original is not None and f.original.status != FindingStatus.confirmed))


def generate_brief(snapshot: AnalysisSnapshot, tone: Tone, lex: Lexicon) -> Brief:
    snap = snapshot.model_copy(deep=True)
    findings = snap.findings
    ctx = reverify(findings, snap.messages, snap.evidence, lex)
    ev = {e.id: e for e in snap.evidence}

    confirmed = ConfirmedRequirements()
    exclusions: list[BriefItem] = []
    unresolved: list[ExcludedItem] = []
    unconfirmed: list[ExcludedItem] = []
    not_stated: list[str] = []
    checklist: list[ChecklistEntry] = []
    integrity_failures = 0

    for f in findings:
        if f.verification.V1.result == VerificationResult.failed:
            integrity_failures += 1
        if f.review_state == ReviewState.rejected:
            continue
        if f.type == FindingType.missing_decision and f.status == FindingStatus.missing:
            not_stated.append(f.title.removeprefix("Not stated: "))
            continue
        if f.type == FindingType.conflict:
            r = f.resolution
            if r and r.resolution_text and not r.chosen_evidence_id:
                ftype = SLOT_TYPE.get(f.slot or "", FindingType.responsibility if (f.slot or "").startswith("responsibility:") else FindingType.constraint)
                if (f.slot or "").startswith("polarity:"):
                    ftype = FindingType((f.slot or "").split(":")[1])
                item = BriefItem(finding_id=f.id, type=ftype, title=f.title.replace("Conflicting", "Resolved"), statement=r.resolution_text,
                                 category=f.category, evidence=[], review_state=f.review_state, confirmed_by="reviewer")
                getattr(confirmed, SECTION[ftype]).append(item)
            elif not (r and (r.chosen_evidence_id or r.resolution_text)):
                unresolved.append(ExcludedItem(finding_id=f.id, title=f.title, type=f.type, status=f.status, reason="Conflicting client statements need a decision."))
            continue
        if f.status in (FindingStatus.unclear, FindingStatus.missing) and not (f.status == FindingStatus.unclear and f.type == FindingType.conflict):
            unresolved.append(ExcludedItem(finding_id=f.id, title=f.title, type=f.type, status=f.status, reason=f.rationale or f"Status is {f.status.value}."))
            continue
        reason = gate_reason(f, ctx)
        if reason is not None:
            unconfirmed.append(ExcludedItem(finding_id=f.id, title=f.title, type=f.type, status=f.status, reason=reason))
            continue
        item = _item(f, ev, _confirmed_by_reviewer(f))
        if f.polarity == Polarity.exclude:
            exclusions.append(item)
            continue
        section = SECTION.get(f.type)
        if section is None:
            continue
        getattr(confirmed, section).append(item)
        if f.type in (FindingType.deliverable, FindingType.feature):
            checklist.append(ChecklistEntry(id=f"C{len(checklist) + 1}", label=f.title, finding_id=f.id))

    # Collapse duplicate titles (the same item restated in several messages)
    for section in SECTION.values():
        items: list[BriefItem] = getattr(confirmed, section)
        merged: dict[str, BriefItem] = {}
        for it in items:
            key = it.title.lower()
            if key in merged:
                merged[key].evidence.extend(e for e in it.evidence if e not in merged[key].evidence)
            else:
                merged[key] = it
        setattr(confirmed, section, list(merged.values()))
    seen_labels: set[str] = set()
    checklist = [c for c in checklist if not (c.label.lower() in seen_labels or seen_labels.add(c.label.lower()))]
    for i, c in enumerate(checklist, 1):
        c.id = f"C{i}"

    questions = sorted((q for q in retone(snap.questions, tone) if not q.dismissed), key=lambda q: (q.answered, PRIORITY_ORDER[q.priority.value]))
    open_q = [q for q in questions if not q.answered]
    coverage = compute_coverage(findings, snap.questions)

    blockers = []
    n_conf = sum(1 for f in findings if f.type == FindingType.conflict and f.id in {u.finding_id for u in unresolved})
    if n_conf:
        blockers.append(f"{n_conf} unresolved conflict(s).")
    p1 = sum(1 for q in open_q if q.priority == Priority.p1)
    if p1:
        blockers.append(f"{p1} open P1 question(s).")
    if integrity_failures:
        blockers.append(f"{integrity_failures} finding(s) failed source-span verification and were excluded.")
    included = sum(len(getattr(confirmed, s)) for s in SECTION.values()) + len(exclusions)
    gate = GateReport(status="passed_with_exclusions" if unconfirmed else "passed", included=included, excluded=len(unconfirmed),
                      integrity_failures=integrity_failures, ready_to_send=not blockers, blockers=blockers)

    deliverables = [i.title for i in confirmed.deliverables]
    name = snap.project_name or "This project"
    overview = (f"{name} is a {PROJECT_LABELS.get(snap.project_type.value, 'general')} project. "
                + (f"Confirmed deliverables: {', '.join(deliverables)}. " if deliverables else "No deliverable is confirmed yet. ")
                + f"{included} item(s) are confirmed; {len(unresolved)} decision(s) remain open and {len(not_stated)} topic(s) are not stated.")

    return Brief(project_name=snap.project_name, project_type=snap.project_type, analysis_mode=snap.analysis_mode,
                 generated_at=datetime.now(UTC), tone=tone, overview=overview, confirmed_requirements=confirmed,
                 deliverables_checklist=checklist, not_stated=not_stated, unresolved_decisions=unresolved, exclusions=exclusions,
                 unconfirmed=unconfirmed, client_questions=questions, coverage=coverage, gate=gate)


def render_markdown(brief: Brief) -> str:
    L: list[str] = []
    title = brief.project_name or "Project brief"
    L += [f"# {title} - Verified Brief", "",
          f"Generated {brief.generated_at:%Y-%m-%d %H:%M} UTC · Analysis mode: `{brief.analysis_mode.value}` · Gate: **{brief.gate.status}**", "",
          "## Project overview", "", brief.overview, ""]
    L += ["## Confirmed requirements", "", "_Only information confirmed by the client's own words or by the reviewer appears here._", ""]
    labels = {"deliverables": "Deliverables", "features": "Features", "constraints": "Constraints", "dates": "Dates", "responsibilities": "Responsibilities"}
    any_item = False
    for key, label in labels.items():
        items = getattr(brief.confirmed_requirements, key)
        if not items:
            continue
        any_item = True
        L += [f"### {label}", ""]
        for it in items:
            src = "; ".join(f'{e.message_id}: "{e.quote}"' for e in it.evidence) or "confirmed by reviewer"
            L.append(f"- **{it.title}** - {src}" + (" _(reviewer)_" if it.confirmed_by == "reviewer" and it.evidence else ""))
        L.append("")
    if not any_item:
        L += ["- None confirmed yet.", ""]
    L += ["## Deliverables checklist", ""]
    L += [f"- [{'x' if c.done else ' '}] {c.label}" for c in brief.deliverables_checklist] or ["- Nothing to check yet."]
    L += ["", "## Not stated", ""]
    L += [f"- {n}" for n in brief.not_stated] or ["- Nothing missing for this project type."]
    L += ["", "## Unresolved decisions", ""]
    L += [f"- **{u.title}** ({u.status.value}) - {u.reason}" for u in brief.unresolved_decisions] or ["- None."]
    L += ["", "## Exclusions", ""]
    L += [f"- {e.title} - explicitly not required" for e in brief.exclusions] or ["- None stated."]
    if brief.unconfirmed:
        L += ["", "## Unconfirmed information (held back)", ""]
        L += [f"- {u.title} - {u.reason}" for u in brief.unconfirmed]
    L += ["", f"## Questions for the client ({brief.tone.value})", ""]
    open_q = [q for q in brief.client_questions if not q.answered]
    L += [f"{i}. [{q.priority.value}] {q.text}" for i, q in enumerate(open_q, 1)] or ["No open questions."]
    answered = [q for q in brief.client_questions if q.answered]
    if answered:
        L += ["", "### Answered", ""] + [f"- {q.text} - **{q.answer or 'answered'}**" for q in answered]
    c = brief.coverage
    L += ["", "## Resolution coverage", "", f"{c.resolved}/{c.needs_resolution} open items resolved ({c.resolution_percent}%). "
          f"{c.reviewed}/{c.total_findings} findings reviewed ({c.review_percent}%).", ""]
    if brief.gate.blockers:
        L += ["**Before sending:** " + " ".join(brief.gate.blockers), ""]
    return "\n".join(L)
