"""Stateless core API: health, samples, analyze, brief, exports, error envelope and limits."""

from unittest.mock import patch

from .conftest import sample


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok" and body["database"] == "ok"
    assert r.headers["x-request-id"] and r.headers["x-content-type-options"] == "nosniff"


def test_samples(client):
    r = client.get("/api/v1/samples")
    ids = {s["id"] for s in r.json()["items"]}
    assert "bakery-whatsapp-hinglish" in ids and len(ids) >= 5
    assert client.get("/api/v1/samples/cafe-branding").status_code == 200
    nf = client.get("/api/v1/samples/nope")
    assert nf.status_code == 404 and nf.json()["error"]["code"] == "not_found"


def _analyze(client, **kw):
    s = sample("bakery-whatsapp-hinglish")
    body = {"conversation": {"raw_text": s.conversation.raw_text}, "project_type": "website", **kw}
    r = client.post("/api/v1/analyze", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def test_analyze_rules_only_without_key(client):
    a = _analyze(client)
    assert a["analysis_mode"] == "rules_only" and a["llm"]["attempted"] is False
    assert {f["status"] for f in a["findings"]} >= {"confirmed", "unclear", "missing", "conflict"}
    assert all(f["review_state"] == "pending" for f in a["findings"])
    assert [s["stage"] for s in a["verification"]["stages"]] == ["V1", "V2", "V3", "V4", "V5", "V6"]


def test_analyze_core_does_not_touch_db(client):
    with patch("app.db.session.get_session_factory", side_effect=AssertionError("DB used")):
        a = _analyze(client)
        r = client.post("/api/v1/briefs/generate", json={"analysis": a, "tone": "short"})
    assert r.status_code == 200, r.text


def test_brief_generate_confirmed_only_and_tones(client):
    a = _analyze(client)
    formal = client.post("/api/v1/briefs/generate", json={"analysis": a, "tone": "formal"}).json()
    short = client.post("/api/v1/briefs/generate", json={"analysis": a, "tone": "short"}).json()
    status = {f["id"]: f["status"] for f in a["findings"]}
    for sec, items in formal["brief"]["confirmed_requirements"].items():
        for i in items:
            assert status[i["finding_id"]] == "confirmed", sec
    assert formal["brief"]["confirmed_requirements"] == short["brief"]["confirmed_requirements"]
    assert [q["id"] for q in formal["brief"]["client_questions"]] == [q["id"] for q in short["brief"]["client_questions"]]
    assert formal["markdown"].startswith("# ")
    assert formal["brief"]["gate"]["stage"] == "V6"


def test_brief_rejects_tampered_snapshot(client):
    a = _analyze(client)
    a["messages"][0]["text"] = "Completely different text"
    r = client.post("/api/v1/briefs/generate", json={"analysis": a})
    assert r.status_code == 200
    assert r.json()["brief"]["gate"]["integrity_failures"] >= 1


def test_exports(client):
    a = _analyze(client)
    md = client.post("/api/v1/exports/markdown", json={"analysis": a, "filename": "bakery brief"})
    assert md.status_code == 200 and md.headers["content-type"].startswith("text/markdown")
    assert 'filename="bakery-brief.md"' in md.headers["content-disposition"]
    pdf = client.post("/api/v1/exports/pdf", json={"analysis": a})
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    bad = client.post("/api/v1/exports/pdf", json={"analysis": a, "filename": "../etc/passwd"})
    assert bad.status_code == 422


def test_validation_error_envelope(client):
    r = client.post("/api/v1/analyze", json={"conversation": {}})
    assert r.status_code == 422
    err = r.json()["error"]
    assert err["code"] == "validation_error" and err["request_id"] and err["details"]


def test_unknown_fields_rejected(client):
    r = client.post("/api/v1/analyze", json={"conversation": {"raw_text": "hi"}, "bogus": 1})
    assert r.status_code == 422


def test_input_limits(client):
    too_many = [{"text": "x"}] * 201
    assert client.post("/api/v1/analyze", json={"conversation": {"messages": too_many}}).status_code == 422
    assert client.post("/api/v1/analyze", json={"conversation": {"raw_text": "   "}}).status_code == 422


def test_body_size_limit(client):
    r = client.post("/api/v1/analyze", content=b"{" + b" " * 3_000_000 + b"}", headers={"content-type": "application/json"})
    assert r.status_code == 413 and r.json()["error"]["code"] == "payload_too_large"


def test_404_envelope(client):
    r = client.get("/api/v1/nothing-here")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"


def test_openapi_lists_core_routes(client):
    paths = client.get("/openapi.json").json()["paths"]
    for p in ("/health", "/api/v1/samples", "/api/v1/analyze", "/api/v1/briefs/generate"):
        assert p in paths
