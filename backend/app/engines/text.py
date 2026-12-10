"""Small, deterministic text helpers that never modify source text."""

from __future__ import annotations

import re
from dataclasses import dataclass

WORD = re.compile(r"[A-Za-z0-9₹$][A-Za-z0-9'’.\-]*")
# Sentence/clause boundary: terminal punctuation followed by whitespace, or line breaks.
BOUNDARY = re.compile(r"(?<=[.!?;])\s+|\n+|\s+-\s+|(?<=\S)\s*(?:,\s*)?(?=\b(?:but|lekin|however|par ab)\b)", re.IGNORECASE)
ABBREVIATIONS = ("rs.", "no.", "e.g.", "i.e.", "etc.", "approx.", "mr.", "mrs.", "dr.", "vs.", "st.")

STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "to", "for", "in", "on", "with", "we", "i", "you", "is", "are", "be", "it",
    "this", "that", "our", "my", "your", "will", "should", "need", "want", "also", "please", "can", "have", "has",
    "hai", "hain", "chahiye", "aur", "bhi", "ki", "ka", "ke", "ko", "se", "mein", "ek", "wala", "wali", "client",
    "provides", "handles", "developer", "deadline", "budget", "excluded", "not", "required",
}


@dataclass(frozen=True)
class Clause:
    start: int
    end: int
    text: str


def words(text: str) -> list[str]:
    return WORD.findall(text)


def segment(text: str) -> list[Clause]:
    """Split a message into clauses with exact offsets into the message text."""
    clauses: list[Clause] = []
    pos = 0
    for m in BOUNDARY.finditer(text):
        if m.start() == 0 and m.end() == 0:
            continue
        before = text[max(0, m.start() - 6):m.start()].lower()
        if any(before.endswith(a) for a in ABBREVIATIONS):
            continue
        _add(text, pos, m.start(), clauses)
        pos = m.end()
    _add(text, pos, len(text), clauses)
    return clauses


def _add(text: str, s: int, e: int, out: list[Clause]) -> None:
    while s < e and (text[s].isspace() or text[s] in "-*•>"):
        s += 1
    while e > s and text[e - 1].isspace():
        e -= 1
    if e > s and re.search(r"\w", text[s:e]):
        out.append(Clause(s, e, text[s:e]))


def stem(word: str) -> str:
    w = word.lower().strip("'’.-")
    for suf in ("ing", "ed", "es", "s"):
        if len(w) > len(suf) + 2 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def content_tokens(text: str) -> set[str]:
    return {stem(w) for w in words(text) if len(w) >= 3 and w.lower() not in STOPWORDS}


NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
MONTHS = r"jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?"
MONTH = re.compile(rf"\b(?:{MONTHS})\b", re.IGNORECASE)


def specifics(text: str) -> set[str]:
    """Concrete claims (numbers, months) that must be grounded in evidence (V4)."""
    out = {n.replace(",", "") for n in NUMBER.findall(text)}
    out |= {m.group(0).lower()[:3] for m in MONTH.finditer(text)}
    return out


def window_before(text: str, idx: int, n_words: int) -> str:
    toks = list(re.finditer(r"\S+", text[:idx]))
    return text[toks[-n_words].start():idx] if len(toks) >= n_words else text[:idx]


def window_after(text: str, idx: int, n_words: int) -> str:
    toks = list(re.finditer(r"\S+", text[idx:]))
    return text[idx: idx + toks[n_words - 1].end()] if len(toks) >= n_words else text[idx:]
