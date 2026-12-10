"""Stages 3-4: extraction, vague terms, missing decisions and genuine conflicts."""

from .conftest import analyze_sync, by_title, sample


def types(r):
    return {(f.type.value, f.title, f.status.value, f.polarity.value) for f in r.findings}


def test_basic_requirements_confirmed_with_evidence():
    r = analyze_sync("We need a website with a contact form and a gallery. Budget is Rs 30,000. Launch by 15th March 2027.", project_type="website")
    t = types(r)
    assert ("deliverable", "Website", "confirmed", "include") in t
    assert ("feature", "Contact form", "confirmed", "include") in t
    assert ("feature", "Gallery", "confirmed", "include") in t
    budget = by_title(r.findings, "Budget: Rs 30,000")[0]
    assert budget.status.value == "confirmed" and budget.value == "INR:30000"
    date = [f for f in r.findings if f.type.value == "date"][0]
    assert date.status.value == "confirmed" and date.slot == "deadline"
    for f in r.findings:
        if f.type.value not in ("missing_decision",):
            assert f.evidence_ids, f.title


def test_vague_terms_never_confirmed():
    r = analyze_sync("I want a modern, simple and professional website that is fast.")
    vague = [f for f in r.findings if f.type.value == "vague_term"]
    assert {v.matched_terms[0].lower() for v in vague} >= {"modern", "simple", "professional", "fast"}
    assert all(v.status.value == "unclear" and not v.brief_eligible for v in vague)


def test_hedged_items_are_unclear():
    r = analyze_sync("We need a website. Maybe a blog, not sure yet.")
    blog = by_title(r.findings, "Blog")[0]
    assert blog.status.value == "unclear"
    assert by_title(r.findings, "Website")[0].status.value == "confirmed"


def test_explicit_exclusions_english_and_hinglish():
    r = analyze_sync("We need a website, no login. Payment gateway nahi chahiye.")
    login = by_title(r.findings, "Login / user accounts")[0]
    pay = by_title(r.findings, "Payment integration")[0]
    assert login.polarity.value == "exclude" and pay.polarity.value == "exclude"
    assert by_title(r.findings, "Website")[0].polarity.value == "include"


def test_not_sure_is_not_negation():
    r = analyze_sync("Not sure about the blog.")
    blog = by_title(r.findings, "Blog")[0]
    assert blog.polarity.value == "include" and blog.status.value == "unclear"


def test_responsibility_extraction():
    r = analyze_sync("We will provide the content and photos. You will handle hosting.")
    titles = {f.title for f in r.findings if f.type.value == "responsibility"}
    assert "Client provides content" in titles and "Client provides photos" in titles
    assert "Developer handles hosting" in titles


def test_relative_dates_are_unclear():
    r = analyze_sync("Need the website by Diwali.")
    d = [f for f in r.findings if f.type.value == "date"][0]
    assert d.status.value == "unclear"


def test_missing_decisions_have_no_evidence():
    r = analyze_sync("We need a website.", project_type="website")
    missing = [f for f in r.findings if f.type.value == "missing_decision"]
    assert {"budget", "deadline", "hosting_domain"} <= {m.slot for m in missing}
    assert all(m.status.value == "missing" and not m.evidence_ids and m.statement == "" for m in missing)


def test_deliverable_implies_project_specific_slots():
    r = analyze_sync("I want an online store for sarees.", project_type="other")
    slots = {f.slot for f in r.findings if f.type.value == "missing_decision"}
    assert {"payment_gateway", "catalog_size", "shipping"} <= slots


def test_budget_conflict_detected_with_both_sides():
    s = sample("bakery-whatsapp-hinglish")
    r = analyze_sync(s.conversation.raw_text, project_type="website")
    conflicts = [f for f in r.findings if f.type.value == "conflict"]
    budget = next(c for c in conflicts if c.slot == "budget")
    assert budget.status.value == "conflict"
    assert {side.message_id for side in budget.conflict.sides} == {"m1", "m4"}
    assert budget.verification.V5.result.value == "pass"
    assert budget.conflict.suggested_evidence_id == budget.conflict.sides[-1].evidence_id  # "Actually ..."
    members = [f for f in r.findings if f.id in budget.related_finding_ids]
    assert len(members) == 2 and all(m.status.value == "conflict" and not m.brief_eligible for m in members)


def test_restated_same_budget_is_not_conflict():
    s = sample("cafe-branding")
    r = analyze_sync(messages=[m.model_dump() for m in s.conversation.messages], project_type="branding_design")
    assert not [f for f in r.findings if f.type.value == "conflict"]
    budgets = [f for f in r.findings if f.slot == "budget"]
    assert budgets and all(b.status.value == "confirmed" for b in budgets)


def test_overlapping_budget_range_is_compatible():
    r = analyze_sync(messages=[{"text": "Budget is 30-40k."}, {"text": "Budget 35k works."}])
    assert not [f for f in r.findings if f.type.value == "conflict"]


def test_platform_conflict():
    s = sample("fitness-app-numbered")
    r = analyze_sync(s.conversation.raw_text, project_type="mobile_app")
    c = [f for f in r.findings if f.type.value == "conflict" and f.slot == "platform"]
    assert len(c) == 1


def test_include_vs_exclude_conflict():
    r = analyze_sync(messages=[{"text": "We need login for customers."}, {"text": "No login please, keep it open."}])
    c = [f for f in r.findings if f.type.value == "conflict"]
    assert len(c) == 1 and c[0].slot.startswith("polarity:")


def test_hedged_statements_do_not_create_conflicts():
    r = analyze_sync(messages=[{"text": "Budget is 50k."}, {"text": "Maybe budget 80k, not sure."}])
    assert not [f for f in r.findings if f.type.value == "conflict"]


def test_reference_site_is_vague():
    r = analyze_sync("Bhai mujhe ek online store chahiye, Myntra jaisa.")
    assert any(f.type.value == "vague_term" and "Myntra" in f.matched_terms[0] for f in r.findings)


# --- Phase 3: India-focused commercial checks (D-026) ---------------------------------

def _missing_slots(r):
    return {f.slot for f in r.findings if f.type.value == "missing_decision"}


def test_payment_terms_gst_and_revisions_are_checked_for_every_project_type():
    for pt in ("website", "ecommerce", "mobile_app", "web_app", "branding_design", "marketing", "other"):
        r = analyze_sync("We need this done properly.", project_type=pt)
        assert {"advance_payment", "gst_invoice", "revisions"} <= _missing_slots(r), pt
        fid = {f.slot: f.id for f in r.findings if f.type.value == "missing_decision"}
        q = {i: x for x in r.questions for i in x.finding_ids}
        assert q[fid["advance_payment"]].text_formal and q[fid["advance_payment"]].text_short
        assert "GST" in q[fid["gst_invoice"]].text_formal


def test_hinglish_advance_and_gst_satisfy_the_slots():
    r = analyze_sync("Website chahiye. 50% advance pehle dunga, baaki payment delivery pe. GST bill chahiye.", project_type="website")
    missing = _missing_slots(r)
    assert "advance_payment" not in missing and "gst_invoice" not in missing


def test_feature_word_advance_booking_does_not_satisfy_payment_terms():
    r = analyze_sync("Customers should be able to place an advance booking for cakes.", project_type="website")
    assert "advance_payment" in _missing_slots(r)


def test_bare_number_ignored_when_clause_has_explicit_amount():
    res = analyze_sync("Client: Message 100: budget is 40k")
    assert [f.value for f in res.findings if f.slot == "budget"] == ["INR:40000"]
    res = analyze_sync("Client: 5000 ka budget hai")
    assert [f.value for f in res.findings if f.slot == "budget"] == ["INR:5000"]
