"""Persistent workspace: auth, projects, conversation, analysis, review, conflicts, questions,
checklist, coverage, versions, collaboration, sharing and project exports."""

from datetime import UTC, datetime, timedelta

from .conftest import auth_headers, sample

BAKERY = sample("bakery-whatsapp-hinglish").conversation.raw_text


# ----------------------------------------------------------------- auth

def test_register_login_me(client):
    h = auth_headers(client, "a@example.com")
    me = client.get("/api/v1/auth/me", headers=h).json()
    assert me["email"] == "a@example.com" and me["is_demo"] is False
    dup = client.post("/api/v1/auth/register", json={"email": "A@example.com", "password": "correct-horse-1", "display_name": "A"})
    assert dup.status_code == 409
    ok = client.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "correct-horse-1"})
    assert ok.status_code == 200 and ok.json()["access_token"]
    bad = client.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "wrong-password"})
    assert bad.status_code == 401 and bad.json()["error"]["code"] == "invalid_credentials"


def test_auth_required_and_bad_token(client):
    assert client.get("/api/v1/projects").status_code == 401
    r = client.get("/api/v1/projects", headers={"Authorization": "Bearer garbage"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "invalid_token"


def test_short_password_rejected(client):
    r = client.post("/api/v1/auth/register", json={"email": "b@example.com", "password": "short", "display_name": "B"})
    assert r.status_code == 422


def test_demo_account_seeds_analysed_project(client):
    r = client.post("/api/v1/auth/demo")
    assert r.status_code == 201
    body = r.json()
    h = {"Authorization": f"Bearer {body['access_token']}"}
    assert body["user"]["is_demo"] is True and body["demo_project_id"]
    a = client.get(f"/api/v1/projects/{body['demo_project_id']}/analysis", headers=h)
    assert a.status_code == 200 and a.json()["analysis"]["analysis_mode"] == "rules_only"


# ----------------------------------------------------------------- helpers

def _project(client, h, raw=BAKERY, **kw):
    r = client.post("/api/v1/projects", json={"name": "Bakery site", "project_type": "website", "raw_text": raw, **kw}, headers=h)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _analyse(client, h, pid, **kw):
    r = client.post(f"/api/v1/projects/{pid}/analyze", json={"use_llm": False, **kw}, headers=h)
    assert r.status_code == 200, r.text
    return r.json()["analysis"]


def _finding(analysis, **match):
    return next(f for f in analysis["findings"] if all(f.get(k) == v for k, v in match.items()))


# ----------------------------------------------------------------- projects & conversation

def test_project_crud_and_conversation(client):
    h = auth_headers(client)
    pid = _project(client, h, raw=None)
    assert client.get("/api/v1/projects", headers=h).json()["total"] == 1
    assert client.patch(f"/api/v1/projects/{pid}", json={"name": "Renamed"}, headers=h).json()["name"] == "Renamed"
    empty = client.post(f"/api/v1/projects/{pid}/analyze", json={}, headers=h)
    assert empty.status_code == 422 and empty.json()["error"]["code"] == "empty_conversation"
    put = client.put(f"/api/v1/projects/{pid}/conversation", json={"raw_text": "1. Need a website\n2. Budget 20k"}, headers=h)
    assert [m["id"] for m in put.json()["messages"]] == ["m1", "m2"]
    add = client.post(f"/api/v1/projects/{pid}/conversation/messages", json={"messages": [{"text": "Deadline 1st March 2027"}]}, headers=h)
    assert add.status_code == 201 and [m["id"] for m in add.json()["messages"]] == ["m1", "m2", "m3"]
    dup = client.post(f"/api/v1/projects/{pid}/conversation/messages", json={"messages": [{"id": "m1", "text": "x"}]}, headers=h)
    assert dup.status_code == 422
    got = client.get(f"/api/v1/projects/{pid}/conversation", headers=h).json()
    assert got["messages"][2]["text"] == "Deadline 1st March 2027"
    a = _analyse(client, h, pid)
    assert len(a["messages"]) == 3
    assert client.get(f"/api/v1/projects/{pid}", headers=h).json()["has_analysis"] is True
    reset = client.post(f"/api/v1/projects/{pid}/reset", headers=h).json()
    assert reset["message_count"] == 0 and reset["has_analysis"] is False
    assert client.delete(f"/api/v1/projects/{pid}", headers=h).status_code == 204
    assert client.get(f"/api/v1/projects/{pid}", headers=h).status_code == 404


def test_other_users_cannot_see_project(client):
    h1 = auth_headers(client, "one@example.com")
    h2 = auth_headers(client, "two@example.com")
    pid = _project(client, h1)
    assert client.get(f"/api/v1/projects/{pid}", headers=h2).status_code == 404
    assert client.get("/api/v1/projects", headers=h2).json()["total"] == 0


# ----------------------------------------------------------------- review & conflicts

def test_review_lifecycle_and_coverage(client):
    h = auth_headers(client)
    pid = _project(client, h)
    a = _analyse(client, h, pid)
    cov0 = client.get(f"/api/v1/projects/{pid}/coverage", headers=h).json()
    assert cov0["resolved"] == 0 and cov0["needs_resolution"] > 0

    blog = _finding(a, title="Blog")
    assert blog["status"] == "unclear"
    r = client.post(f"/api/v1/projects/{pid}/findings/{blog['id']}/review", json={"action": "reject"}, headers=h)
    assert r.status_code == 200 and r.json()["finding"]["review_state"] == "rejected"
    assert r.json()["coverage"]["resolved"] == 1

    vague = _finding(a, type="vague_term")
    bad = client.post(f"/api/v1/projects/{pid}/findings/{vague['id']}/review", json={"action": "relabel", "status": "confirmed"}, headers=h)
    assert bad.status_code == 422
    ok = client.post(f"/api/v1/projects/{pid}/findings/{vague['id']}/review",
                     json={"action": "edit", "title": "Clean white design with bakery colours", "type": "constraint", "status": "confirmed"}, headers=h)
    assert ok.status_code == 200, ok.text
    edited = ok.json()["finding"]
    assert edited["review_state"] == "edited" and edited["status"] == "confirmed"

    reset = client.post(f"/api/v1/projects/{pid}/findings/{blog['id']}/review", json={"action": "reset"}, headers=h).json()
    assert reset["finding"]["review_state"] == "pending" and reset["finding"]["status"] == "unclear"

    added = client.post(f"/api/v1/projects/{pid}/findings", json={"type": "feature", "title": "Instagram feed", "statement": "Show latest posts"}, headers=h)
    assert added.status_code == 201 and added.json()["finding"]["review_state"] == "added_by_user"
    bad_quote = client.post(f"/api/v1/projects/{pid}/findings", json={"type": "feature", "title": "X", "evidence_message_id": "m1", "evidence_quote": "never said"}, headers=h)
    assert bad_quote.status_code == 422 and bad_quote.json()["error"]["code"] == "evidence_not_found"
    no_conflict = client.post(f"/api/v1/projects/{pid}/findings", json={"type": "conflict", "status": "conflict", "title": "X"}, headers=h)
    assert no_conflict.status_code == 422

    only_rejected = client.get(f"/api/v1/projects/{pid}/findings?review_state=added_by_user", headers=h).json()["items"]
    assert [f["title"] for f in only_rejected] == ["Instagram feed"]
    assert all(f["type"] == "conflict" for f in client.get(f"/api/v1/projects/{pid}/findings?type=conflict", headers=h).json()["items"])
    brief = client.post(f"/api/v1/projects/{pid}/brief", json={}, headers=h).json()["brief"]
    feats = {i["title"] for i in brief["confirmed_requirements"]["features"]}
    cons = {i["title"] for i in brief["confirmed_requirements"]["constraints"]}
    assert "Instagram feed" in feats and "Clean white design with bakery colours" in cons
    assert client.post(f"/api/v1/projects/{pid}/findings/F999/review", json={"action": "accept"}, headers=h).status_code == 404


def test_conflict_resolution(client):
    h = auth_headers(client)
    pid = _project(client, h)
    a = _analyse(client, h, pid)
    c = _finding(a, type="conflict", slot="budget")
    side_ids = [s["evidence_id"] for s in c["conflict"]["sides"]]
    wrong = client.post(f"/api/v1/projects/{pid}/conflicts/{c['id']}/resolve", json={"chosen_evidence_id": "E999"}, headers=h)
    assert wrong.status_code == 422
    not_conflict = _finding(a, title="Website")
    assert client.post(f"/api/v1/projects/{pid}/conflicts/{not_conflict['id']}/resolve", json={"chosen_evidence_id": side_ids[0]}, headers=h).status_code == 422
    r = client.post(f"/api/v1/projects/{pid}/conflicts/{c['id']}/resolve", json={"chosen_evidence_id": side_ids[-1]}, headers=h)
    assert r.status_code == 200 and r.json()["finding"]["resolution"]["chosen_evidence_id"] == side_ids[-1]
    cur = client.get(f"/api/v1/projects/{pid}/analysis", headers=h).json()["analysis"]
    members = [f for f in cur["findings"] if f["id"] in c["related_finding_ids"]]
    chosen = [m for m in members if m["status"] == "confirmed"]
    assert len(chosen) == 1 and chosen[0]["title"] == "Budget: 60k"
    brief = client.post(f"/api/v1/projects/{pid}/brief", json={}, headers=h).json()["brief"]
    titles = {i["title"] for i in brief["confirmed_requirements"]["constraints"]}
    assert "Budget: 60k" in titles and "Budget: 40k" not in titles


def test_questions_and_checklist(client):
    h = auth_headers(client)
    pid = _project(client, h)
    _analyse(client, h, pid)
    q = client.get(f"/api/v1/projects/{pid}/questions", headers=h).json()
    assert q["items"] and q["tone"] == "formal"
    short = client.get(f"/api/v1/projects/{pid}/questions?tone=short", headers=h).json()
    assert short["tone"] == "short" and [x["id"] for x in short["items"]] == [x["id"] for x in q["items"]]
    qid = q["items"][0]["id"]
    upd = client.patch(f"/api/v1/projects/{pid}/questions/{qid}", json={"answered": True, "answer": "60k final"}, headers=h)
    assert upd.status_code == 200 and upd.json()["answered"] is True
    assert client.get(f"/api/v1/projects/{pid}/coverage", headers=h).json()["open_questions"] == len(q["items"]) - 1

    cl = client.get(f"/api/v1/projects/{pid}/checklist", headers=h).json()
    assert cl["total"] >= 1 and cl["done"] == 0
    item = cl["items"][0]["id"]
    assert client.patch(f"/api/v1/projects/{pid}/checklist/{item}", json={"done": True}, headers=h).json()["done"] is True
    new = client.post(f"/api/v1/projects/{pid}/checklist", json={"label": "Domain purchase"}, headers=h)
    assert new.status_code == 201 and new.json()["added_by_user"] is True
    assert client.delete(f"/api/v1/projects/{pid}/checklist/{new.json()['id']}", headers=h).status_code == 204
    assert client.get(f"/api/v1/projects/{pid}/checklist", headers=h).json()["done"] == 1


def test_reanalysis_preserves_reviews(client):
    h = auth_headers(client)
    pid = _project(client, h)
    a = _analyse(client, h, pid)
    blog = _finding(a, title="Blog")
    client.post(f"/api/v1/projects/{pid}/findings/{blog['id']}/review", json={"action": "reject"}, headers=h)
    client.post(f"/api/v1/projects/{pid}/conversation/messages", json={"messages": [{"text": "Also need a contact form."}]}, headers=h)
    c = _finding(a, type="conflict", slot="budget")
    client.post(f"/api/v1/projects/{pid}/conflicts/{c['id']}/resolve", json={"chosen_evidence_id": c["conflict"]["sides"][-1]["evidence_id"]}, headers=h)
    client.post(f"/api/v1/projects/{pid}/findings", json={"type": "feature", "title": "Instagram feed"}, headers=h)
    q = client.get(f"/api/v1/projects/{pid}/questions", headers=h).json()["items"][0]
    client.patch(f"/api/v1/projects/{pid}/questions/{q['id']}", json={"answered": True, "answer": "ok"}, headers=h)

    client.post(f"/api/v1/projects/{pid}/conversation/messages", json={"messages": [{"text": "Also need a contact form."}]}, headers=h)
    r = client.post(f"/api/v1/projects/{pid}/analyze", json={"use_llm": False}, headers=h).json()
    a2 = r["analysis"]
    assert r["carried_over_reviews"] == 3
    assert _finding(a2, title="Blog")["review_state"] == "rejected"
    assert _finding(a2, title="Contact form")["status"] == "confirmed"
    assert _finding(a2, title="Instagram feed")["review_state"] == "added_by_user"
    c2 = _finding(a2, type="conflict", slot="budget")
    assert c2["resolution"]["chosen_evidence_id"] in {s["evidence_id"] for s in c2["conflict"]["sides"]}
    assert _finding(a2, title="Budget: 60k")["status"] == "confirmed"
    assert any(x["answered"] for x in a2["questions"])

    fresh = client.post(f"/api/v1/projects/{pid}/analyze", json={"use_llm": False, "preserve_review": False}, headers=h).json()
    assert fresh["carried_over_reviews"] == 0 and _finding(fresh["analysis"], title="Blog")["review_state"] == "pending"


# ----------------------------------------------------------------- versions

def test_versions_and_compare(client):
    h = auth_headers(client)
    pid = _project(client, h)
    a = _analyse(client, h, pid)  # creates v1
    blog = _finding(a, title="Blog")
    client.post(f"/api/v1/projects/{pid}/findings/{blog['id']}/review", json={"action": "reject"}, headers=h)
    v2 = client.post(f"/api/v1/projects/{pid}/versions", json={"label": "After review"}, headers=h)
    assert v2.status_code == 201 and v2.json()["number"] == 2
    lst = client.get(f"/api/v1/projects/{pid}/versions", headers=h).json()
    assert [v["number"] for v in lst] == [2, 1] or [v["number"] for v in lst] == [1, 2]
    detail = client.get(f"/api/v1/projects/{pid}/versions/1", headers=h).json()
    assert detail["snapshot"]["findings"]
    cmp = client.get(f"/api/v1/projects/{pid}/versions/compare?from=1&to=2", headers=h).json()
    changed = {c["title"]: c["changes"] for c in cmp["changed"]}
    assert "Blog" in changed and changed["Blog"]["review_state"] == ["pending", "rejected"]
    assert cmp["coverage_delta"] > 0
    assert client.get(f"/api/v1/projects/{pid}/versions/9", headers=h).status_code == 404
    assert client.get(f"/api/v1/projects/{pid}/versions/compare?from=1&to=9", headers=h).status_code == 404


# ----------------------------------------------------------------- members & sharing

def test_members_and_roles(client):
    owner = auth_headers(client, "owner@example.com")
    editor = auth_headers(client, "ed@example.com", "Ed")
    viewer = auth_headers(client, "vi@example.com", "Vi")
    pid = _project(client, owner)
    a = _analyse(client, owner, pid)
    assert client.post(f"/api/v1/projects/{pid}/members", json={"email": "nobody@example.com"}, headers=owner).status_code == 404
    e = client.post(f"/api/v1/projects/{pid}/members", json={"email": "ed@example.com", "role": "editor"}, headers=owner)
    assert e.status_code == 201
    client.post(f"/api/v1/projects/{pid}/members", json={"email": "vi@example.com", "role": "viewer"}, headers=owner)
    assert client.post(f"/api/v1/projects/{pid}/members", json={"email": "vi@example.com"}, headers=owner).status_code == 409
    assert len(client.get(f"/api/v1/projects/{pid}/members", headers=viewer).json()) == 3

    blog = _finding(a, title="Blog")
    assert client.post(f"/api/v1/projects/{pid}/findings/{blog['id']}/review", json={"action": "accept"}, headers=editor).status_code == 200
    denied = client.post(f"/api/v1/projects/{pid}/findings/{blog['id']}/review", json={"action": "reject"}, headers=viewer)
    assert denied.status_code == 403 and denied.json()["error"]["code"] == "insufficient_role"
    assert client.get(f"/api/v1/projects/{pid}/analysis", headers=viewer).status_code == 200
    assert client.post(f"/api/v1/projects/{pid}/members", json={"email": "x@example.com"}, headers=editor).status_code == 403
    assert client.delete(f"/api/v1/projects/{pid}", headers=editor).status_code == 403

    vid = e.json()["user_id"]
    assert client.patch(f"/api/v1/projects/{pid}/members/{vid}", json={"role": "viewer"}, headers=owner).json()["role"] == "viewer"
    me_owner = client.get("/api/v1/auth/me", headers=owner).json()["id"]
    assert client.delete(f"/api/v1/projects/{pid}/members/{me_owner}", headers=owner).status_code == 422
    vi_id = client.get("/api/v1/auth/me", headers=viewer).json()["id"]
    assert client.delete(f"/api/v1/projects/{pid}/members/{vi_id}", headers=viewer).status_code == 204  # leave
    assert client.get(f"/api/v1/projects/{pid}", headers=viewer).status_code == 404


def test_share_links(client, app):
    h = auth_headers(client)
    pid = _project(client, h)
    _analyse(client, h, pid)
    r = client.post(f"/api/v1/projects/{pid}/share-links", json={"expires_in_days": 7}, headers=h)
    assert r.status_code == 201
    link = r.json()
    assert link["token"] and link["url_path"] == f"/api/v1/shared/{link['token']}"
    view = client.get(link["url_path"])
    assert view.status_code == 200 and view.json()["read_only"] is True and view.json()["brief"]
    listed = client.get(f"/api/v1/projects/{pid}/share-links", headers=h).json()
    assert listed[0]["token"] is None and listed[0]["access_count"] == 1
    assert client.get("/api/v1/shared/not-a-real-token").status_code == 404
    assert client.delete(f"/api/v1/projects/{pid}/share-links/{link['id']}", headers=h).status_code == 204
    assert client.get(link["url_path"]).status_code == 404


def test_share_link_expiry(client):
    import asyncio

    from sqlalchemy import update

    from app.db.session import get_session_factory
    from app.models import ShareLink

    h = auth_headers(client)
    pid = _project(client, h)
    link = client.post(f"/api/v1/projects/{pid}/share-links", json={"expires_in_days": 1}, headers=h).json()

    async def expire():
        async with get_session_factory()() as s:
            await s.execute(update(ShareLink).values(expires_at=datetime.now(UTC) - timedelta(minutes=1)))
            await s.commit()

    client.portal.call(expire) if hasattr(client, "portal") and client.portal else asyncio.run(expire())
    assert client.get(link["url_path"]).status_code == 404


# ----------------------------------------------------------------- project exports

def test_project_exports(client):
    h = auth_headers(client)
    pid = _project(client, h)
    _analyse(client, h, pid)
    md = client.get(f"/api/v1/projects/{pid}/export/markdown?tone=short", headers=h)
    assert md.status_code == 200 and "## Confirmed requirements" in md.text
    pdf = client.get(f"/api/v1/projects/{pid}/export/pdf", headers=h)
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"


def test_project_list_coverage_matches_coverage_endpoint(client):
    """The batched list computation (Phase 3, D-024) must equal the full per-project state rebuild."""
    h = auth_headers(client)
    pids = [_project(client, h, name=f"P{i}") for i in range(3)]
    for pid in pids[:2]:
        a = _analyse(client, h, pid)
        c = _finding(a, type="conflict", slot="budget")
        client.post(f"/api/v1/projects/{pid}/conflicts/{c['id']}/resolve", json={"chosen_evidence_id": c["conflict"]["sides"][-1]["evidence_id"]}, headers=h)
        q = client.get(f"/api/v1/projects/{pid}/questions", headers=h).json()["items"][0]
        client.patch(f"/api/v1/projects/{pid}/questions/{q['id']}", json={"answered": True, "answer": "Yes"}, headers=h)
    rows = {p["id"]: p for p in client.get("/api/v1/projects", headers=h).json()["items"]}
    for pid in pids:
        single = client.get(f"/api/v1/projects/{pid}", headers=h).json()
        assert rows[pid]["resolution_percent"] == single["resolution_percent"]
        if pid in pids[:2]:
            cov = client.get(f"/api/v1/projects/{pid}/coverage", headers=h).json()
            assert rows[pid]["resolution_percent"] == cov["resolution_percent"] > 0
