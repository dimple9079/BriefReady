"""Stage 3 (and the evidence-bearing half of stage 4): rules-first extraction.

Each finding is tied to an exact clause of a single message. Status is decided
by explainable cues: hedges and alternatives make an item unclear, explicit
negation produces an exclusion, and items mentioned without any request cue
stay unclear rather than being promoted to confirmed requirements.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

from app.engines.evidence import EvidenceRegistry
from app.engines.lexicon import Lexicon, TermEntry
from app.engines.text import MONTHS, Clause, segment, window_after, window_before, words
from app.schemas.analysis import Finding, Message
from app.schemas.enums import FindingSource, FindingStatus, FindingType, Polarity, Severity

AMOUNT = re.compile(
    r"(?P<cur>rs\.?|inr|₹|\$|usd)?\s*(?P<a>\d+(?:[.,]\d+)*)\s*(?P<ua>k|thousand|lakh|lakhs|lac|l)?"
    r"(?:\s*(?:-|to|se)\s*(?P<cur2>rs\.?|inr|₹|\$)?\s*(?P<b>\d+(?:[.,]\d+)*)\s*(?P<ub>k|thousand|lakh|lakhs|lac|l)?)?(?![\w%])",
    re.IGNORECASE,
)
BUDGET_CONTEXT = re.compile(r"budget|price|cost|pay|paisa|rs\.?|inr|₹|\$|usd|\bk\b|lakh|lac|thousand|charges|quote", re.IGNORECASE)
NOT_MONEY_UNIT = re.compile(r"^\s*(?:pages?|screens?|products?|items?|days?|din|weeks?|hafte|months?|mahine|years?|hours?|users?|sections?|revisions?|rounds?|%|am|pm|st|nd|rd|th)\b", re.IGNORECASE)
PAGES = re.compile(r"(?P<n>\d+)(?:\s*(?:-|to)\s*(?P<m>\d+))?\s*(?P<u>pages?|screens?)\b", re.IGNORECASE)

ABS_DATE = re.compile(
    rf"\b\d{{1,2}}(?:st|nd|rd|th)?\s+(?:of\s+)?(?:{MONTHS})(?:,?\s+\d{{4}})?\b"
    rf"|\b(?:{MONTHS})\s+\d{{1,2}}(?:st|nd|rd|th)?(?:,?\s+\d{{4}})?\b"
    r"|\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4}\b",
    re.IGNORECASE,
)
NUMWORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5}
DURATION = re.compile(r"\b(?P<n>\d+|one|two|three|four|five|six|ek|teen|char|chaar|paanch)\s*(?P<u>days?|din|weeks?|hafte|hafton|months?|mahine|mahina)\b", re.IGNORECASE)
REL_DATE = re.compile(
    r"\bnext\s+(?:week|month)\b|\bthis\s+(?:week|month)\b|\bend\s+of\s+(?:the\s+)?(?:week|month)\b|\bmonth[\s\-]end\b"
    r"|\b(?:agle|agla)\s+(?:hafte|mahine|week|month)\b|\btomorrow\b|\bkal\s+tak\b"
    r"|\b(?:by|on|before|till|until)\s+(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b"
    r"|\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\s+tak\b"
    r"|\b(?:diwali|holi|eid|christmas|new\s+year|navratri|dussehra|ganesh\s+chaturthi|raksha\s+bandhan|pongal|onam)\b",
    re.IGNORECASE,
)
DEADLINE_CONTEXT = re.compile(r"\b(?:by|before|deadline|launch|live|ready|deliver|delivery|complete|done|finish|tak|within|in|till|until|need it|chahiye|ho jana)\b", re.IGNORECASE)
EXCLUSIVE = re.compile(r"\b(?:only|sirf|just|bas|keval)\b", re.IGNORECASE)
LIST_CLAUSE_MAX_WORDS = 10


@dataclass
class _Match:
    kind: str
    entry: TermEntry
    start: int
    end: int


def _amount_value(num: str, unit: str | None) -> float:
    v = float(num.replace(",", ""))
    u = (unit or "").lower()
    if u in ("k", "thousand"):
        v *= 1_000
    elif u in ("lakh", "lakhs", "lac", "l"):
        v *= 100_000
    return v


def duration_days(n: str, unit: str) -> int:
    k = NUMWORDS.get(n.lower())
    count = k if k is not None else int(n)
    u = unit.lower()
    if u.startswith(("week", "haft")):
        return count * 7
    if u.startswith(("month", "mahin")):
        return count * 30
    return count


@lru_cache(maxsize=8)
def _alternative_pattern(cues: tuple[str, ...]) -> re.Pattern[str] | None:
    """One compiled regex equivalent to testing each alternative cue as a whole word."""
    parts = [re.escape(c.strip()) for c in cues if c.strip()]
    return re.compile(r"\b(?:" + "|".join(parts) + r")\b", re.IGNORECASE) if parts else None


class RuleExtractor:
    def __init__(self, lex: Lexicon, registry: EvidenceRegistry) -> None:
        self.lex = lex
        self.reg = registry
        self._alt = _alternative_pattern(tuple(lex.alternative))

    # ------------------------------------------------------------------ helpers
    def _finding(self, msg: Message, clause: Clause, *, type_: FindingType, status: FindingStatus, title: str,
                 matched: list[str], severity: Severity, rationale: str, category: str | None = None,
                 slot: str | None = None, value: str | None = None, polarity: Polarity = Polarity.include,
                 span: tuple[int, int] | None = None) -> Finding:
        s, e = span or (clause.start, clause.end)
        ev = self.reg.add(msg.id, s, e)
        return Finding(id="", type=type_, status=status, severity=severity, title=title, statement=ev.quote,
                       category=category, slot=slot, value=value, polarity=polarity, evidence_ids=[ev.id],
                       matched_terms=matched, rationale=rationale, source=FindingSource.rules)

    def _hedged(self, text: str) -> str | None:
        m = self.lex.hedge.search(text)
        return m.group(0) if m else None

    def _negated(self, clause: str, start: int, end: int) -> bool:
        before = window_before(clause, start, 4)
        after = window_after(clause, end, 4)
        if self.lex.negation_exceptions.search(before + " " + after):
            stripped_before = self.lex.negation_exceptions.sub(" ", before)
            stripped_after = self.lex.negation_exceptions.sub(" ", after)
        else:
            stripped_before, stripped_after = before, after
        if self.lex.negation_forward.search(stripped_before):
            # "no X but Y": the negator must be the nearest cue before the term
            return True
        return bool(self.lex.negation_backward.search(stripped_after))

    def _term_matches(self, text: str) -> list[_Match]:
        found: list[_Match] = []
        for kind in ("deliverable", "feature", "technical"):
            for entry in self.lex.terms[kind]:
                for m in entry.pattern.finditer(text):
                    found.append(_Match(kind, entry, m.start(), m.end()))
        found.sort(key=lambda x: (-(x.end - x.start), x.start))
        kept: list[_Match] = []
        for f in found:
            if all(f.end <= k.start or f.start >= k.end for k in kept):
                kept.append(f)
        kept.sort(key=lambda x: x.start)
        return kept

    # ------------------------------------------------------------------ main
    def extract(self, messages: list[Message]) -> list[Finding]:
        out: list[Finding] = []
        for msg in messages:
            for clause in segment(msg.text):
                out.extend(self._clause(msg, clause))
        return out

    def _clause(self, msg: Message, clause: Clause) -> list[Finding]:
        text = clause.text
        res: list[Finding] = []
        hedge = self._hedged(text)
        is_question = text.rstrip().endswith("?")
        has_request = bool(self.lex.request.search(text))
        short_list = len(words(text)) <= LIST_CLAUSE_MAX_WORDS
        matches = self._term_matches(text)
        alt = bool(self._alt and self._alt.search(text))
        exclusive = bool(EXCLUSIVE.search(text))
        same_kind_counts: dict[str, int] = {}
        for m in matches:
            same_kind_counts[m.kind] = same_kind_counts.get(m.kind, 0) + 1

        for m in matches:
            surface = text[m.start:m.end]
            negated = self._negated(text, m.start, m.end)
            polarity = Polarity.exclude if negated else Polarity.include
            if negated:
                status, why = FindingStatus.confirmed, f'Client explicitly excluded "{surface}".'
            elif hedge:
                status, why = FindingStatus.unclear, f'Mentioned with hedging ("{hedge}"); not a firm requirement.'
            elif alt and same_kind_counts.get(m.kind, 0) > 1:
                status, why = FindingStatus.unclear, "Presented as one of several alternatives."
            elif is_question:
                status, why = FindingStatus.unclear, "Raised as a question, not a decision."
            elif has_request or short_list:
                status, why = FindingStatus.confirmed, f'Client stated "{surface}" with an explicit request.' if has_request else f'Client listed "{surface}".'
            else:
                status, why = FindingStatus.unclear, "Mentioned without an explicit request."

            if m.kind == "technical":
                value = m.entry.value
                if value and exclusive and m.entry.slot == "platform":
                    value = f"only:{value}"
                res.append(self._finding(
                    msg, clause, type_=FindingType.constraint, status=status, title=m.entry.label, matched=[surface],
                    severity=Severity.medium if m.entry.slot != "platform" else Severity.high, rationale=why,
                    category="technical", slot=m.entry.slot, value=value,
                    polarity=polarity))
            else:
                ftype = FindingType.deliverable if m.kind == "deliverable" else FindingType.feature
                res.append(self._finding(
                    msg, clause, type_=ftype, status=status, title=m.entry.label, matched=[surface],
                    severity=Severity.high if ftype == FindingType.deliverable else Severity.medium, rationale=why,
                    category="integration" if m.entry.label in ("Payment integration", "WhatsApp integration", "Maps / location") else None,
                    slot=None, value=m.entry.label.lower(), polarity=polarity))

        res.extend(self._budget(msg, clause, hedge))
        res.extend(self._pages(msg, clause, hedge))
        res.extend(self._dates(msg, clause, hedge))
        res.extend(self._responsibility(msg, clause, hedge))
        res.extend(self._vague(msg, clause))
        return res

    def _budget(self, msg: Message, clause: Clause, hedge: str | None) -> list[Finding]:
        text = clause.text
        if not BUDGET_CONTEXT.search(text):
            return []
        out = []
        matches = list(AMOUNT.finditer(text))
        explicit = [m for m in matches if m.group("cur") or m.group("ua") or m.group("ub") or m.group("cur2")]
        for m in matches:
            if not (m.group("cur") or m.group("ua") or m.group("ub") or m.group("cur2")):
                if not re.search(r"budget|price|cost|charges", text, re.IGNORECASE):
                    continue
                if explicit:  # "Order 100: budget 40k" -> the bare number is not the amount
                    continue
            if NOT_MONEY_UNIT.match(text[m.end():]) or ABS_DATE.search(text[max(0, m.start() - 12): m.end() + 12]) and not m.group("cur"):
                continue
            a = _amount_value(m.group("a"), m.group("ua") or m.group("ub"))
            if a < 100 and not (m.group("ua") or m.group("ub")):
                continue
            cur = "USD" if (m.group("cur") or "").lower() in ("$", "usd") else "INR"
            value = f"{cur}:{a:.0f}"
            if m.group("b"):
                b = _amount_value(m.group("b"), m.group("ub"))
                value = f"{cur}:{min(a, b):.0f}-{max(a, b):.0f}"
            surface = text[m.start():m.end()].strip()
            status = FindingStatus.unclear if hedge else FindingStatus.confirmed
            why = f'Hedged budget ("{hedge}").' if hedge else f'Client stated budget "{surface}".'
            out.append(self._finding(msg, clause, type_=FindingType.constraint, status=status, title=f"Budget: {surface}",
                                     matched=[surface], severity=Severity.high, rationale=why, category="budget",
                                     slot="budget", value=value))
        return out

    def _pages(self, msg: Message, clause: Clause, hedge: str | None) -> list[Finding]:
        out = []
        for m in PAGES.finditer(clause.text):
            surface = m.group(0)
            value = f"{m.group('n')}-{m.group('m')}" if m.group("m") else m.group("n")
            status = FindingStatus.unclear if hedge else FindingStatus.confirmed
            out.append(self._finding(msg, clause, type_=FindingType.constraint, status=status, title=f"Page count: {surface}",
                                     matched=[surface], severity=Severity.medium, rationale="Client stated the number of pages/screens.",
                                     category="page_count", slot="page_scope", value=value))
        return out

    def _dates(self, msg: Message, clause: Clause, hedge: str | None) -> list[Finding]:
        text = clause.text
        out = []
        deadline_ctx = bool(DEADLINE_CONTEXT.search(text))
        seen: list[tuple[int, int]] = []
        for kind, rx in (("absolute", ABS_DATE), ("duration", DURATION), ("relative", REL_DATE)):
            for m in rx.finditer(text):
                if any(not (m.end() <= s or m.start() >= e) for s, e in seen):
                    continue
                seen.append((m.start(), m.end()))
                surface = m.group(0)
                if kind == "duration":
                    value = f"P{duration_days(m.group('n'), m.group('u'))}D"
                else:
                    value = re.sub(r"\s+", " ", surface.lower())
                if hedge:
                    status, why = FindingStatus.unclear, f'Hedged timing ("{hedge}").'
                elif kind == "absolute":
                    status, why = FindingStatus.confirmed, f'Client stated the date "{surface}".'
                elif kind == "duration":
                    status, why = FindingStatus.confirmed, f'Client stated the timeframe "{surface}".'
                else:
                    status, why = FindingStatus.unclear, f'"{surface}" is relative or ambiguous; an exact calendar date is needed.'
                is_deadline = deadline_ctx
                out.append(self._finding(msg, clause, type_=FindingType.date, status=status,
                                         title=f"{'Deadline' if is_deadline else 'Date'}: {surface}", matched=[surface],
                                         severity=Severity.high if is_deadline else Severity.medium, rationale=why,
                                         category=kind, slot="deadline" if is_deadline else None, value=value))
        return out

    def _responsibility(self, msg: Message, clause: Clause, hedge: str | None) -> list[Finding]:
        text = clause.text
        client = self.lex.resp_client.search(text)
        dev = self.lex.resp_developer.search(text)
        if not (client or dev):
            return []
        owner = "client" if client and (not dev or client.start() < dev.start()) else "developer"
        cue = (client if owner == "client" else dev).group(0)
        out = []
        seen = set()
        for item in self.lex.responsibility_items:
            m = item.pattern.search(text)
            if not m or item.label in seen:
                continue
            seen.add(item.label)
            surface = text[m.start():m.end()]
            title = f"Client provides {item.label}" if owner == "client" else f"Developer handles {item.label}"
            status = FindingStatus.unclear if hedge else FindingStatus.confirmed
            out.append(self._finding(msg, clause, type_=FindingType.responsibility, status=status, title=title,
                                     matched=[cue, surface], severity=Severity.medium,
                                     rationale=f'Responsibility stated with "{cue}".', category=owner,
                                     slot=f"responsibility:{item.label}", value=owner))
        return out

    def _vague(self, msg: Message, clause: Clause) -> list[Finding]:
        out = []
        text = clause.text
        taken: list[tuple[int, int]] = []
        for v in self.lex.vague:
            for m in v.pattern.finditer(text):
                if any(not (m.end() <= s or m.start() >= e) for s, e in taken):
                    continue
                if re.match(r"\s*regards", text[m.end():], re.IGNORECASE):
                    continue
                taken.append((m.start(), m.end()))
                surface = text[m.start():m.end()]
                out.append(self._finding(msg, clause, type_=FindingType.vague_term, status=FindingStatus.unclear,
                                         title=f'Vague term: "{surface}"', matched=[surface], severity=Severity(v.severity),
                                         rationale=f'"{surface}" is subjective ({v.aspect}) and cannot be treated as a specification.',
                                         category=v.term, slot=None, value=v.term))
        return out
