"""Stage 7: prioritised client questions in formal and short tones.

Both tones are rendered from the same slot values (term, label, quotes), so a
tone switch never changes which decision is being asked about.
"""

from __future__ import annotations

from app.engines.lexicon import Lexicon
from app.schemas.analysis import Evidence, Finding, Question
from app.schemas.enums import SEVERITY_TO_PRIORITY, FindingStatus, FindingType, Polarity, ReviewState, Tone

PRIORITY_ORDER = {"P1": 0, "P2": 1, "P3": 2}


def _short_quote(q: str, limit: int = 90) -> str:
    q = " ".join(q.split())
    return q if len(q) <= limit else q[: limit - 1].rstrip() + "…"


def _templates(f: Finding, lex: Lexicon, ev: dict[str, Evidence], by_id: dict[str, Finding] | None = None) -> tuple[str, str, str] | None:
    quotes = [ev[e].quote for e in f.evidence_ids if e in ev]
    if f.type == FindingType.missing_decision:
        slot = lex.slots.get(f.slot or "")
        if slot is None:
            label = f.title.removeprefix("Not stated: ")
            return f"Could you please confirm the {label.lower()} for this project?", f"What about {label.lower()}?", f.slot or "missing"
        return slot.question_formal, slot.question_short, slot.id
    if f.type == FindingType.vague_term:
        term = f.matched_terms[0] if f.matched_terms else f.title
        entry = next((v for v in lex.vague if v.term == f.value), None)
        formal = (entry.question_formal if entry else 'You mentioned "{term}". Could you please clarify what you mean?').replace("{term}", term)
        short = (entry.question_short if entry else 'What do you mean by "{term}"?').replace("{term}", term)
        return formal, short, "vague_term"
    if f.type == FindingType.conflict and f.status == FindingStatus.conflict:
        sides = [s for s in (f.conflict.sides if f.conflict else []) if s.evidence_id in ev]
        if len(sides) >= 2:
            topic = f.title.removeprefix("Conflicting ").split(":")[0].strip().lower() or "this point"
            members = [m for m in ((by_id or {}).get(r) for r in f.related_finding_ids) if m is not None]

            def wording(side) -> str:
                # Prefer the client's own wording (member title "Budget: 40k" -> "40k").
                m = next((m for m in members if side.evidence_id in m.evidence_ids), None)
                if m is None:
                    return _short_quote(ev[side.evidence_id].quote, 50)
                label = m.title.split(":", 1)[1].strip() if ":" in m.title else m.title
                return f"{label} only" if (m.value or "").startswith("only:") and "only" not in label.lower() else label

            values = [wording(s) for s in sides]
            parts_f = " and ".join(f'"{v}" ({s.message_id})' for v, s in zip(values, sides, strict=True))
            parts_s = " or ".join(values)
            return (f"We noticed differing details about the {topic}: {parts_f}. Could you please confirm which one is final?",
                    f"{topic.capitalize()}: {parts_s}? Which one is final?", "conflict")
    if f.status == FindingStatus.unclear and quotes:
        q = _short_quote(quotes[0])
        label = f.title
        if f.type == FindingType.date:
            return (f'You mentioned "{q}". Could you please confirm the exact date this refers to?',
                    f'"{_short_quote(q, 50)}" - which exact date?', "date")
        if f.type == FindingType.responsibility:
            return (f'You mentioned "{q}". Could you please confirm who will be responsible for this?',
                    f'"{_short_quote(q, 50)}" - who will handle this?', "responsibility")
        if f.type == FindingType.conflict:
            return (f'Some details about {label.lower()} seem to differ. Could you please confirm the final decision?',
                    f"Can you confirm the final decision on {label.lower()}?", "conflict")
        verb = "excluded" if f.polarity == Polarity.exclude else "included"
        return (f'You mentioned "{q}". Could you please confirm whether {label} should be {verb} in the scope?',
                f"{label} - should we include it? Yes or no?" if verb == "included" else f"{label} - confirm we leave it out?",
                f.type.value)
    return None


def build_questions(findings: list[Finding], evidence: list[Evidence], lex: Lexicon, tone: Tone,
                    message_order: dict[str, int]) -> list[Question]:
    ev = {e.id: e for e in evidence}
    by_id = {f.id: f for f in findings}
    candidates: list[tuple[tuple, Finding, tuple[str, str, str]]] = []
    seen_keys: set[str] = set()
    covered_by_conflict = {fid for f in findings if f.type == FindingType.conflict for fid in f.related_finding_ids}
    for f in findings:
        if f.review_state == ReviewState.rejected or f.status == FindingStatus.confirmed:
            continue
        if f.id in covered_by_conflict:
            continue  # the conflict question already covers it
        t = _templates(f, lex, ev, by_id)
        if t is None:
            continue
        key = f"{f.type.value}:{f.slot or f.value or f.title}".lower()
        if key in seen_keys:
            continue
        seen_keys.add(key)
        first_msg = min((message_order.get(ev[e].message_id, 0) for e in f.evidence_ids if e in ev), default=10_000)
        prio = SEVERITY_TO_PRIORITY[f.severity]
        candidates.append(((PRIORITY_ORDER[prio.value], first_msg), f, t))
    candidates.sort(key=lambda c: c[0])
    out = []
    for i, (_, f, (formal, short, cat)) in enumerate(candidates, 1):
        prio = SEVERITY_TO_PRIORITY[f.severity]
        out.append(Question(id=f"Q{i}", finding_ids=[f.id], priority=prio, category=cat,
                            text=formal if tone == Tone.formal else short, text_formal=formal, text_short=short))
    return out


def retone(questions: list[Question], tone: Tone) -> list[Question]:
    return [q.model_copy(update={"text": q.text_formal if tone == Tone.formal else q.text_short}) for q in questions]
