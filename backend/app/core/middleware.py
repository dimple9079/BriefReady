"""Request ID, body-size limit and security headers (pure ASGI, no extra deps)."""

from __future__ import annotations

import json
import logging
import time
import uuid

from starlette.types import ASGIApp, Message, Receive, Scope, Send

log = logging.getLogger("briefready.http")

SECURITY_HEADERS = [
    (b"x-content-type-options", b"nosniff"),
    (b"x-frame-options", b"DENY"),
    (b"referrer-policy", b"no-referrer"),
    (b"cache-control", b"no-store"),
]


class RequestContextMiddleware:
    def __init__(self, app: ASGIApp, max_body: int) -> None:
        self.app = app
        self.max_body = max_body

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        rid = next((v.decode() for k, v in scope.get("headers", []) if k == b"x-request-id"), None) or uuid.uuid4().hex
        rid = rid[:64]
        scope.setdefault("state", {})["request_id"] = rid
        length = next((v for k, v in scope.get("headers", []) if k == b"content-length"), None)
        if length is not None and length.isdigit() and int(length) > self.max_body:
            await self._reject(send, rid)
            return

        received = 0

        async def limited_receive() -> Message:
            nonlocal received
            msg = await receive()
            if msg["type"] == "http.request":
                received += len(msg.get("body", b""))
                if received > self.max_body:
                    raise _TooLarge()
            return msg

        start = time.perf_counter()

        async def send_wrapper(msg: Message) -> None:
            if msg["type"] == "http.response.start":
                headers = list(msg.get("headers", []))
                headers.append((b"x-request-id", rid.encode()))
                headers.extend(SECURITY_HEADERS)
                msg["headers"] = headers
                log.info("%s %s -> %s (%.1f ms) rid=%s", scope.get("method"), scope.get("path"), msg["status"],
                         (time.perf_counter() - start) * 1000, rid)
            await send(msg)

        try:
            await self.app(scope, limited_receive, send_wrapper)
        except _TooLarge:
            await self._reject(send, rid)

    async def _reject(self, send: Send, rid: str) -> None:
        body = json.dumps({"error": {"code": "payload_too_large", "message": f"Request body exceeds {self.max_body} bytes.",
                                     "details": [], "request_id": rid}}).encode()
        await send({"type": "http.response.start", "status": 413,
                    "headers": [(b"content-type", b"application/json"), (b"x-request-id", rid.encode()), *SECURITY_HEADERS]})
        await send({"type": "http.response.body", "body": body})


class _TooLarge(Exception):
    pass


class UnhandledErrorMiddleware:
    """Innermost guard: turn unexpected exceptions into the standard JSON 500 *inside* the CORS layer.

    Starlette's own catch-all runs outside every middleware, so its 500 carries no CORS headers and browsers
    report it as a network failure. Catching here keeps the safe error body and lets the client show it.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = False

        async def track(msg: Message) -> None:
            nonlocal started
            if msg["type"] == "http.response.start":
                started = True
            await send(msg)

        try:
            await self.app(scope, receive, track)
        except _TooLarge:
            raise
        except Exception:
            log.exception("Unhandled error on %s %s", scope.get("method"), scope.get("path"))
            if started:
                raise
            rid = scope.get("state", {}).get("request_id")
            body = json.dumps({"error": {"code": "internal_error", "message": "An unexpected error occurred.",
                                         **({"request_id": rid} if rid else {})}}).encode()
            await send({"type": "http.response.start", "status": 500, "headers": [(b"content-type", b"application/json")]})
            await send({"type": "http.response.body", "body": body})
