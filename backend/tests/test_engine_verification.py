"""Stage 5 (V1-V5), stage 7 brief gate (V6), questions, tone and coverage."""

from app.engines.brief import generate_brief, render_markdown
from app.engines.coverage import compute_coverage
from app.schemas.analysis import AnalysisSnapshot
from app.schemas.enums import Tone

from .conftest import analyze_sync, by_title, sample


def _snap(r):
    return AnalysisSnapshot.from_analysis(r)


def test_all_rules_findings_pass_v1_and_report_has_six_stages():
    r = analyze_sync(sample("bakery-whatsapp-hinglish").conversation.raw_text, project_type="website")
    assert [s.stage for s in r.verification.stages] == ["V1", "V2", "V3", "V4", "V5", "V6"]
    assert r.verification.stages[0].failed == 0
    # Evidence IDs and stage names are separate namespaces
    assert all(e.id.startswith("E") for e in r.evidence)


def test_v6_brief_only_contains_confirmed(lex):
    r = analyze_sync(sample("bakery-whatsapp-hinglish").conversation.raw_text, project_type="website")
    b = generate_brief(_snap(r), Tone.formal, lex)
    included_ids = {i.finding_id for sec in ("deliverables", "features", "constraints", "dates", "responsibilities")
                    for i in getattr(b.confirmed_requirements, sec)}
    status = {f.id: f.status.value for f in r.findings}
    assert included_ids and all(status[i] == "confirmed" for i in included_ids)
    titles = {i.title for i in b.confirmed_requirements.constraints}
    assert "Budget: 40k" not in titles and "Budget: 60k" not in titles  # unresolved conflict
    assert any(e.title == "Login / user accounts" for e in b.exclusions)
    assert "Hosting and domain" in b.not_stated
    assert b.gate.ready_to_send is False and b.gate.blockers


def test_v1_detects_tampered_evidence(lex):
    r = analyze_sync("We need a website with a blog.")
    snap = _snap(r)
    snap.evidence[0] = snap.evidence[0].model_copy(update={"quote": "We need a mobile app"})
    b = generate_brief(snap, Tone.formal, lex)
    assert b.gate.integrity_failures >= 1
    assert not b.confirmed_requirements.deliverables
    assert b.gate.status == "passed_with_exclusions"


def test_v4_rejects_unsupported_specifics(lex):
    r = analyze_sync("Budget is 40k.")
    snap = _snap(r)
    f = next(f for f in snap.findings if f.slot == "budget")
    f.title = "Budget: 90k"  # tampered, not reviewer-edited
    b = generate_brief(snap, Tone.formal, lex)
    assert not b.confirmed_requirements.constraints
    assert any("V4" in u.reason for u in b.unconfirmed)


def test_v3_rejects_confirmed_vague_term(lex):
    r = analyze_sync("I want a modern website.")
    snap = _snap(r)
    vague = next(f for f in snap.findings if f.type.value == "vague_term")
    vague.status = vague.status.__class__("confirmed")
    b = generate_brief(snap, Tone.formal, lex)
    assert all(i.finding_id != vague.id for i in b.confirmed_requirements.features + b.confirmed_requirements.constraints)


def test_resolved_conflict_enters_brief(lex):
    r = analyze_sync(sample("bakery-whatsapp-hinglish").conversation.raw_text, project_type="website")
    snap = _snap(r)
    c = next(f for f in snap.findings if f.type.value == "conflict" and f.slot == "budget")
    from app.schemas.analysis import ConflictResolution

    c.resolution = ConflictResolution(chosen_evidence_id=c.conflict.sides[-1].evidence_id)
    c.review_state = c.review_state.__class__("accepted")
    b = generate_brief(snap, Tone.formal, lex)
    assert "Budget: 60k" in {i.title for i in b.confirmed_requirements.constraints}
    assert "Budget: 40k" not in {i.title for i in b.confirmed_requirements.constraints}


def test_rejected_findings_excluded(lex):
    r = analyze_sync("We need a website with a blog.")
    snap = _snap(r)
    blog = by_title(snap.findings, "Blog")[0]
    blog.review_state = blog.review_state.__class__("rejected")
    b = generate_brief(snap, Tone.formal, lex)
    assert "Blog" not in {i.title for i in b.confirmed_requirements.features}


def test_questions_both_tones_same_meaning():
    r = analyze_sync("I want a modern website, jaldi chahiye.", project_type="website", tone="short")
    assert r.questions
    for q in r.questions:
        assert q.text == q.text_short and q.text_formal and q.finding_ids
    vague_q = next(q for q in r.questions if q.category == "vague_term" and "modern" in q.text_formal)
    assert "modern" in vague_q.text_short
    assert r.questions[0].priority.value == "P1"  # deadline/budget first


def test_questions_sorted_by_priority():
    r = analyze_sync("We need a modern website.", project_type="website")
    order = [q.priority.value for q in r.questions]
    assert order == sorted(order)


def test_coverage_meter():
    r = analyze_sync("We need a modern website. Maybe a blog.", project_type="website")
    cov = r.coverage
    assert cov.needs_resolution > 0 and cov.resolved == 0 and cov.resolution_percent == 0.0
    blog = by_title(r.findings, "Blog")[0]
    blog.review_state = blog.review_state.__class__("rejected")
    cov2 = compute_coverage(r.findings, r.questions)
    assert cov2.resolved == 1


def test_markdown_render(lex):
    r = analyze_sync(sample("clinic-booking-email").conversation.messages[0].text, project_type="web_app")
    md = render_markdown(generate_brief(_snap(r), Tone.formal, lex))
    for heading in ("## Project overview", "## Confirmed requirements", "## Deliverables checklist", "## Not stated",
                    "## Unresolved decisions", "## Exclusions", "## Questions for the client"):
        assert heading in md
    assert "Payment integration - explicitly not required" in md


def test_all_samples_analyse_without_llm():
    from app.services.analysis_service import load_samples

    for s in load_samples():
        conv = s.conversation
        r = analyze_sync(conv.raw_text, [m.model_dump() for m in conv.messages] if conv.messages else None, project_type=s.project_type.value)
        assert r.analysis_mode.value == "rules_only" and r.findings
