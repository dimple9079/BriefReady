"""Outgoing webhooks: signed JSON POSTs with retries and a delivery log.

Payload: {"id", "event", "created_at", "project_id", "data"}
Headers: X-BriefReady-Event, X-BriefReady-Delivery, X-BriefReady-Signature: sha256=<hex HMAC of body>
"""

from __future__ import annotations

import asyncio
import ipaddress
import json
import logging
import socket
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import NotFound, Unprocessable
from app.core.security import new_token, sign_payload
from app.db.base import new_id
from app.db.session import get_session_factory
from app.models import Project, Webhook, WebhookDelivery
from app.repositories import workspace as repo
from app.schemas.enums import WebhookEvent
from app.schemas.workspace import WebhookCreate, WebhookDeliveryOut, WebhookOut, WebhookUpdate

log = logging.getLogger("briefready.webhooks")
_transport: httpx.AsyncBaseTransport | None = None


def set_transport(transport: httpx.AsyncBaseTransport | None) -> None:
    """Test hook: route deliveries through a mock transport."""
    global _transport
    _transport = transport


def validate_target(url: str) -> None:
    s = get_settings()
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise Unprocessable("Webhook URL must be an absolute http(s) URL.", code="invalid_webhook_url")
    if s.is_production and parsed.scheme != "https":
        raise Unprocessable("Webhook URL must use https.", code="invalid_webhook_url")
    if s.webhook_allow_private_targets:
        return
    host = parsed.hostname
    try:
        infos = socket.getaddrinfo(host, None)
        addrs = {ipaddress.ip_address(i[4][0]) for i in infos}
    except (socket.gaierror, ValueError) as exc:
        raise Unprocessable("Webhook host could not be resolved.", code="invalid_webhook_url") from exc
    if any(a.is_private or a.is_loopback or a.is_link_local or a.is_reserved or a.is_multicast or a.is_unspecified for a in addrs):
        raise Unprocessable("Webhook URL must not point to a private or local address.", code="invalid_webhook_url")


def webhook_out(w: Webhook, reveal: bool = False) -> WebhookOut:
    return WebhookOut(id=w.id, url=w.url, events=[WebhookEvent(e) for e in w.events], description=w.description, active=w.active,
                      secret=w.secret if reveal else None, secret_hint=f"…{w.secret[-4:]}", created_at=w.created_at)


def delivery_out(d: WebhookDelivery) -> WebhookDeliveryOut:
    return WebhookDeliveryOut(id=d.id, event=d.event, attempts=d.attempts, success=d.success, status_code=d.status_code,
                              error=d.error, created_at=d.created_at)


async def create(db: AsyncSession, p: Project, body: WebhookCreate) -> WebhookOut:
    url = str(body.url)
    validate_target(url)
    w = Webhook(project_id=p.id, url=url, secret="whsec_" + new_token(24), events=sorted({e.value for e in body.events}),
                active=body.active, description=body.description)
    db.add(w)
    await db.commit()
    await db.refresh(w)
    return webhook_out(w, reveal=True)


async def _get(db: AsyncSession, p: Project, webhook_id: str) -> Webhook:
    w = await db.get(Webhook, webhook_id)
    if w is None or w.project_id != p.id:
        raise NotFound("Webhook not found.")
    return w


async def update(db: AsyncSession, p: Project, webhook_id: str, body: WebhookUpdate) -> WebhookOut:
    w = await _get(db, p, webhook_id)
    if body.url is not None:
        validate_target(str(body.url))
        w.url = str(body.url)
    if body.events is not None:
        w.events = sorted({e.value for e in body.events})
    if body.description is not None:
        w.description = body.description
    if body.active is not None:
        w.active = body.active
    await db.commit()
    return webhook_out(w)


async def delete(db: AsyncSession, p: Project, webhook_id: str) -> None:
    await db.delete(await _get(db, p, webhook_id))
    await db.commit()


async def list_deliveries(db: AsyncSession, p: Project, webhook_id: str) -> list[WebhookDeliveryOut]:
    w = await _get(db, p, webhook_id)
    return [delivery_out(d) for d in await repo.deliveries(db, w.id)]


def build_payload(project_id: str, event: WebhookEvent, data: dict[str, Any]) -> dict[str, Any]:
    return {"id": new_id(), "event": event.value, "created_at": datetime.now(UTC).isoformat(), "project_id": project_id, "data": data}


async def _deliver(w: Webhook, payload: dict[str, Any]) -> WebhookDelivery:
    s = get_settings()
    body = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode()
    headers = {"Content-Type": "application/json", "User-Agent": "BriefReady-Webhooks/1.0", "X-BriefReady-Event": payload["event"],
               "X-BriefReady-Delivery": payload["id"], "X-BriefReady-Signature": sign_payload(w.secret, body)}
    d = WebhookDelivery(webhook_id=w.id, event=payload["event"], payload=payload)
    try:
        validate_target(w.url)  # re-check at send time (DNS may have changed)
    except Unprocessable as exc:
        d.error = exc.message
        return d
    for attempt in range(1, s.webhook_max_attempts + 1):
        d.attempts = attempt
        try:
            async with httpx.AsyncClient(timeout=s.webhook_timeout_seconds, transport=_transport, follow_redirects=False) as client:
                r = await client.post(w.url, content=body, headers=headers)
            d.status_code = r.status_code
            if 200 <= r.status_code < 300:
                d.success, d.error = True, None
                return d
            d.error = f"HTTP {r.status_code}"
            if 400 <= r.status_code < 500 and r.status_code != 429:
                return d
        except httpx.HTTPError as exc:
            d.error = f"{type(exc).__name__}: {exc}"[:500]
        if attempt < s.webhook_max_attempts:
            await asyncio.sleep(0.2 * 2 ** (attempt - 1))
    return d


async def dispatch(project_id: str, event: WebhookEvent, data: dict[str, Any], only_webhook_id: str | None = None) -> None:
    """Run in a background task with its own session; never raises into the request."""
    try:
        async with get_session_factory()() as db:
            hooks = [w for w in await repo.webhooks(db, project_id)
                     if (only_webhook_id is None and w.active and event.value in w.events) or w.id == only_webhook_id]
            for w in hooks:
                d = await _deliver(w, build_payload(project_id, event, data))
                db.add(d)
            await db.commit()
    except Exception:  # noqa: BLE001
        log.exception("Webhook dispatch failed for project %s", project_id)
