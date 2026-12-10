"""Webhooks: registration, signed delivery, retries, delivery log, SSRF guard."""

import hashlib
import hmac
import json
import socket

import httpx
import pytest

from app.core.config import get_settings
from app.core.errors import Unprocessable
from app.services import webhook_service

from .conftest import auth_headers, sample


@pytest.fixture
def captured():
    calls: list[httpx.Request] = []
    state = {"status": 200}

    def handler(req: httpx.Request) -> httpx.Response:
        calls.append(req)
        return httpx.Response(state["status"])

    webhook_service.set_transport(httpx.MockTransport(handler))
    yield calls, state
    webhook_service.set_transport(None)


def _setup(client):
    h = auth_headers(client)
    pid = client.post("/api/v1/projects", json={"name": "P", "project_type": "website",
                                                "raw_text": sample("bakery-whatsapp-hinglish").conversation.raw_text}, headers=h).json()["id"]
    return h, pid


def test_webhook_crud_signed_delivery_and_log(client, captured):
    calls, _ = captured
    h, pid = _setup(client)
    r = client.post(f"/api/v1/projects/{pid}/webhooks", json={"url": "https://hooks.example.com/br", "events": ["analysis.completed", "finding.reviewed"]}, headers=h)
    assert r.status_code == 201
    hook = r.json()
    secret = hook["secret"]
    assert secret and hook["secret_hint"].endswith(secret[-4:])
    assert client.get(f"/api/v1/projects/{pid}/webhooks", headers=h).json()[0]["secret"] is None

    a = client.post(f"/api/v1/projects/{pid}/analyze", json={"use_llm": False}, headers=h).json()["analysis"]
    assert len(calls) == 1  # version.created not subscribed
    req = calls[0]
    assert req.headers["x-briefready-event"] == "analysis.completed"
    expected = "sha256=" + hmac.new(secret.encode(), req.content, hashlib.sha256).hexdigest()
    assert hmac.compare_digest(req.headers["x-briefready-signature"], expected)
    body = json.loads(req.content)
    assert body["project_id"] == pid and body["data"]["analysis_mode"] == "rules_only"

    fid = a["findings"][0]["id"]
    client.post(f"/api/v1/projects/{pid}/findings/{fid}/review", json={"action": "accept"}, headers=h)
    assert calls[-1].headers["x-briefready-event"] == "finding.reviewed"

    t = client.post(f"/api/v1/projects/{pid}/webhooks/{hook['id']}/test", headers=h)
    assert t.status_code == 202 and calls[-1].headers["x-briefready-event"] == "webhook.test"
    log = client.get(f"/api/v1/projects/{pid}/webhooks/{hook['id']}/deliveries", headers=h).json()
    assert len(log) == 3 and all(d["success"] for d in log)

    off = client.patch(f"/api/v1/projects/{pid}/webhooks/{hook['id']}", json={"active": False}, headers=h)
    assert off.json()["active"] is False
    n = len(calls)
    client.post(f"/api/v1/projects/{pid}/analyze", json={"use_llm": False}, headers=h)
    assert len(calls) == n
    assert client.delete(f"/api/v1/projects/{pid}/webhooks/{hook['id']}", headers=h).status_code == 204


def test_webhook_retries_on_5xx_and_stops_on_4xx(client, captured, monkeypatch):
    calls, state = captured
    monkeypatch.setattr(webhook_service.asyncio, "sleep", _nosleep)
    h, pid = _setup(client)
    hook = client.post(f"/api/v1/projects/{pid}/webhooks", json={"url": "https://hooks.example.com/x", "events": ["webhook.test"]}, headers=h).json()
    state["status"] = 503
    client.post(f"/api/v1/projects/{pid}/webhooks/{hook['id']}/test", headers=h)
    assert len(calls) == get_settings().webhook_max_attempts
    state["status"] = 404
    client.post(f"/api/v1/projects/{pid}/webhooks/{hook['id']}/test", headers=h)
    log = client.get(f"/api/v1/projects/{pid}/webhooks/{hook['id']}/deliveries", headers=h).json()
    by_code = {d["status_code"]: d for d in log}
    assert by_code[503]["attempts"] == 3 and not by_code[503]["success"]
    assert by_code[404]["attempts"] == 1


async def _nosleep(_):
    return None


def test_viewer_cannot_manage_webhooks(client):
    h, pid = _setup(client)
    v = auth_headers(client, "viewer@example.com", "V")
    client.post(f"/api/v1/projects/{pid}/members", json={"email": "viewer@example.com", "role": "viewer"}, headers=h)
    r = client.post(f"/api/v1/projects/{pid}/webhooks", json={"url": "https://hooks.example.com/x", "events": ["webhook.test"]}, headers=v)
    assert r.status_code == 403


def test_ssrf_guard(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "webhook_allow_private_targets", False)

    def fake(host, *_a, **_k):
        ip = {"internal.example.com": "10.0.0.5", "metadata.example.com": "169.254.169.254", "public.example.com": "93.184.216.34"}[host]
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 0))]

    monkeypatch.setattr(webhook_service.socket, "getaddrinfo", fake)
    for bad in ("https://internal.example.com/x", "https://metadata.example.com/", "ftp://public.example.com/"):
        with pytest.raises(Unprocessable):
            webhook_service.validate_target(bad)
    webhook_service.validate_target("https://public.example.com/hook")


def test_invalid_event_rejected(client):
    h, pid = _setup(client)
    r = client.post(f"/api/v1/projects/{pid}/webhooks", json={"url": "https://hooks.example.com/x", "events": ["nope"]}, headers=h)
    assert r.status_code == 422
