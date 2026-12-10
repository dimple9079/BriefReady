"""Regression tests for maximum-size inputs and error responses staying readable cross-origin."""

from fastapi import APIRouter

ORIGIN = "http://localhost:5173"


def _max_conversation() -> str:
    # 200 messages (the API maximum) repeating one budget with small variations: previously the conflict
    # summary exceeded the Finding title/statement limits and the request failed with a 500.
    return "\n".join(
        f"[12/03/24, 10:{i % 60:02d}] Priya: Message {i}: we need a modern website with online ordering, "
        f"budget is {(i + 1) * 10}k, login nahi chahiye, photos hum denge."
        for i in range(200)
    )


def test_max_size_conversation_with_many_conflicting_values(client):
    r = client.post("/api/v1/analyze", json={"conversation": {"raw_text": _max_conversation()}})
    assert r.status_code == 200, r.text
    conflicts = [f for f in r.json()["findings"] if f["type"] == "conflict" and f["slot"] == "budget"]
    assert conflicts
    c = conflicts[0]
    assert len(c["title"]) <= 500 and len(c["statement"]) <= 4000
    # Summary text is shortened, the evidence is not: every involved side is still listed.
    assert len(c["conflict"]["sides"]) == len(c["evidence_ids"]) > 6
    assert "more)" in c["title"]  # long value lists are summarised


def test_unexpected_error_returns_json_with_cors_headers(app, client):
    router = APIRouter()

    @router.get("/__boom")
    async def boom():
        raise RuntimeError("secret internal detail")

    app.include_router(router)
    r = client.get("/__boom", headers={"Origin": ORIGIN})
    assert r.status_code == 500
    assert r.json()["error"]["code"] == "internal_error"
    assert "secret" not in r.text
    assert r.headers.get("access-control-allow-origin") == ORIGIN


def test_payload_too_large_keeps_cors_headers(client):
    r = client.post("/api/v1/analyze", content=b"x" * (3 * 1024 * 1024),
                    headers={"Origin": ORIGIN, "Content-Type": "application/json"})
    assert r.status_code == 413
    assert r.headers.get("access-control-allow-origin") == ORIGIN
