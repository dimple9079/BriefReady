"""Evidence registry: one Evidence record per unique (message, span)."""

from __future__ import annotations

from app.schemas.analysis import Evidence, Message


class EvidenceRegistry:
    def __init__(self, messages: list[Message], existing: list[Evidence] | None = None) -> None:
        self.messages = {m.id: m for m in messages}
        self.items: list[Evidence] = []
        self._by_span: dict[tuple[str, int, int], Evidence] = {}
        self._counter = 0
        for ev in existing or []:
            self.items.append(ev)
            self._by_span[(ev.message_id, ev.start, ev.end)] = ev
            num = ev.id[1:]
            if ev.id.startswith("E") and num.isdigit():
                self._counter = max(self._counter, int(num))

    def add(self, message_id: str, start: int, end: int) -> Evidence:
        key = (message_id, start, end)
        if key in self._by_span:
            return self._by_span[key]
        msg = self.messages[message_id]
        self._counter += 1
        ev = Evidence(id=f"E{self._counter}", message_id=message_id, quote=msg.text[start:end], start=start, end=end)
        self.items.append(ev)
        self._by_span[key] = ev
        return ev

    def locate(self, message_id: str | None, quote: str) -> Evidence | None:
        """Find an exact quote (used for LLM output). Returns None when the quote is not verbatim."""
        quote = quote.strip()
        if not quote:
            return None
        candidates = [self.messages[message_id]] if message_id in self.messages else list(self.messages.values())
        for msg in candidates:
            idx = msg.text.find(quote)
            if idx >= 0:
                return self.add(msg.id, idx, idx + len(quote))
        return None

    def get(self, evidence_id: str) -> Evidence | None:
        return next((e for e in self.items if e.id == evidence_id), None)
