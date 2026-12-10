"""Stages 1-2: conversation input parsing and message identification.

Every message text is an exact slice of what the client sent. Nothing is
rewritten or normalised; offsets back into the raw paste are preserved.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.engines.lexicon import Lexicon
from app.engines.text import words
from app.schemas.analysis import ConversationInput, Message

WHATSAPP_LINE = re.compile(
    r"^\[?(?P<ts>\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4},?\s+\d{1,2}[:.]\d{2}(?:[:.]\d{2})?\s*(?:[AaPp]\.?\s?[Mm]\.?)?)\]?\s*(?:-\s*)?"
    r"(?P<sender>[^:\n\]]{1,60}?):\s",
    re.MULTILINE,
)
NUMBERED_LINE = re.compile(r"^[ \t]*(?:(?:message|msg)[ \t]*)?#?(?P<num>\d{1,3})[ \t]*[.):\-][ \t]+", re.MULTILINE | re.IGNORECASE)
SPEAKER_LINE = re.compile(r"^(?P<sender>[A-Z][\w .'\-]{0,40}?):[ \t]+", re.MULTILINE)
BLANK_SPLIT = re.compile(r"\n[ \t]*\n+")
NON_LATIN = re.compile(r"[\u0900-\u097F\u0600-\u06FF\u0980-\u0DFF]")


@dataclass
class _Span:
    start: int
    end: int
    sender: str | None = None
    timestamp: str | None = None


def _trim(raw: str, start: int, end: int) -> tuple[int, int]:
    while start < end and raw[start].isspace():
        start += 1
    while end > start and raw[end - 1].isspace():
        end -= 1
    return start, end


def _split_by_headers(raw: str, matches: list[re.Match[str]], with_meta: bool) -> list[_Span]:
    spans: list[_Span] = []
    for i, m in enumerate(matches):
        nxt = matches[i + 1].start() if i + 1 < len(matches) else len(raw)
        s, e = _trim(raw, m.end(), nxt)
        if e > s:
            sender = m.groupdict().get("sender")
            ts = m.groupdict().get("ts")
            spans.append(_Span(s, e, sender.strip() if sender else None, ts.strip() if (ts and with_meta) else None))
    # Text before the first header (e.g. an export banner) is kept as its own message
    if matches:
        s, e = _trim(raw, 0, matches[0].start())
        if e > s:
            spans.insert(0, _Span(s, e))
    return spans


def split_raw(raw: str) -> tuple[list[_Span], str]:
    wa = list(WHATSAPP_LINE.finditer(raw))
    if wa:
        return _split_by_headers(raw, wa, with_meta=True), "whatsapp"
    num = list(NUMBERED_LINE.finditer(raw))
    if len(num) >= 2:
        return _split_by_headers(raw, num, with_meta=False), "numbered"
    spk = list(SPEAKER_LINE.finditer(raw))
    if len(spk) >= 2:
        return _split_by_headers(raw, spk, with_meta=False), "speaker"
    blocks: list[_Span] = []
    pos = 0
    for m in BLANK_SPLIT.finditer(raw):
        s, e = _trim(raw, pos, m.start())
        if e > s:
            blocks.append(_Span(s, e))
        pos = m.end()
    s, e = _trim(raw, pos, len(raw))
    if e > s:
        blocks.append(_Span(s, e))
    if len(blocks) >= 2:
        return blocks, "paragraphs"
    s, e = _trim(raw, 0, len(raw))
    return [_Span(s, e)], "single"


def detect_language(text: str, lex: Lexicon) -> str:
    toks = [w.lower() for w in words(text)]
    if not toks:
        return "en"
    hits = sum(1 for t in toks if t in lex.hinglish_markers)
    if hits >= 2 and hits / len(toks) >= 0.12:
        return "hinglish"
    return "en"


def parse_conversation(conv: ConversationInput, lex: Lexicon) -> tuple[list[Message], str, list[str]]:
    """Return (messages, input_format, warnings)."""
    warnings: list[str] = []
    messages: list[Message] = []
    if conv.raw_text is not None:
        raw = conv.raw_text
        spans, fmt = split_raw(raw)
        for i, sp in enumerate(spans):
            text = raw[sp.start:sp.end]
            messages.append(Message(id=f"m{i + 1}", index=i, sender=sp.sender, timestamp=sp.timestamp,
                                    text=text, raw_start=sp.start, raw_end=sp.end, language=detect_language(text, lex)))
    else:
        fmt = "messages"
        used = {m.id for m in conv.messages or [] if m.id}
        counter = 0
        for i, m in enumerate(conv.messages or []):
            mid = m.id
            if not mid:
                counter += 1
                while f"m{counter}" in used:
                    counter += 1
                mid = f"m{counter}"
                used.add(mid)
            messages.append(Message(id=mid, index=i, sender=m.sender, timestamp=m.timestamp, text=m.text,
                                    language=detect_language(m.text, lex)))
    if any(NON_LATIN.search(m.text) for m in messages):
        warnings.append("Some messages use a non-Latin script. The rules engine supports English and romanized Hinglish; those parts may be under-detected.")
    return messages, fmt, warnings
