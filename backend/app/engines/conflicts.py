"""Stage 4: genuine conflict detection.

Only firm (confirmed) statements that occupy the same decision slot with
incompatible values are treated as conflicts. Restatements of the same value,
overlapping ranges, and hedged mentions are not conflicts.
"""

from __future__ import annotations

import re
from itertools import combinations

from app.engines.evidence import EvidenceRegistry
from app.engines.lexicon import Lexicon
from app.schemas.analysis import ConflictDetail, ConflictSide, Finding, Message
from app.schemas.enums import FindingSource, FindingStatus, FindingType, Polarity, Severity

SLOT_LABELS = {"budget": "budget", "deadline": "deadline", "platform": "target platforms", "stack": "technology / platform choice",
               "page_scope": "page count"}
MONTH_IDX = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def _range(value: str) -> tuple[str, float, float] | None:
    m = re.fullmatch(r"(INR|USD):(\d+(?:\.\d+)?)(?:-(\d+(?:\.\d+)?))?", value or "")
    if not m:
        return None
    a = float(m.group(2))
    b = float(m.group(3)) if m.group(3) else a
    return m.group(1), a, b


def _pages(value: str) -> tuple[int, int] | None:
    m = re.fullmatch(r"(\d+)(?:-(\d+))?", value or "")
    if not m:
        return None
    a = int(m.group(1))
    return a, int(m.group(2)) if m.group(2) else a


def _date_key(value: str) -> tuple[str, str] | None:
    v = (value or "").lower()
    m = re.fullmatch(r"p(\d+)d", v)
    if m:
        return "duration", m.group(1)
    day = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\b", v)
    mon = next((MONTH_IDX[k] for k in MONTH_IDX if re.search(rf"\b{k}", v)), None)
    if day and mon:
        year = re.search(r"\b(\d{4})\b", v)
        return "absolute", f"{year.group(1) if year else '*'}-{mon:02d}-{int(day.group(1)):02d}"
    num = re.fullmatch(r"(\d{1,2})[/\-](\d{1,2})[/\-](\d{2,4})", v)
    if num:
        return "absolute", f"{num.group(3)}-{int(num.group(2)):02d}-{int(num.group(1)):02d}"
    iso = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", v)
    if iso:
        return "absolute", v
    return None


def incompatible(slot: str, a: str | None, b: str | None) -> bool:
    """Deterministic incompatibility check used by detection and by V5."""
    if a is None or b is None or a == b:
        return False
    if slot == "budget":
        ra, rb = _range(a), _range(b)
        if not ra or not rb or ra[0] != rb[0]:
            return False
        return ra[2] < rb[1] * 0.95 or rb[2] < ra[1] * 0.95
    if slot == "page_scope":
        pa, pb = _pages(a), _pages(b)
        return bool(pa and pb and (pa[1] < pb[0] or pb[1] < pa[0]))
    if slot == "deadline":
        ka, kb = _date_key(a), _date_key(b)
        if not ka or not kb or ka[0] != kb[0]:
            return False
        if ka[0] == "duration":
            x, y = int(ka[1]), int(kb[1])
            return abs(x - y) > 0.25 * max(x, y)
        ya, yb = ka[1][:4], kb[1][:4]
        if "*" in (ya, yb):
            return ka[1][5:] != kb[1][5:]
        return ka[1] != kb[1]
    if slot == "platform":
        sa, ea = _platform_set(a)
        sb, eb = _platform_set(b)
        return (ea and bool(sb - sa)) or (eb and bool(sa - sb))
    if slot in ("stack",) or slot.startswith("responsibility:") or slot.startswith("polarity:"):
        return a != b
    return False


def _platform_set(value: str) -> tuple[set[str], bool]:
    exclusive = value.startswith("only:")
    items = value.removeprefix("only:").split("+")
    return {i for i in items if i}, exclusive


def _clip(text: str, limit: int) -> str:
    """Fit summary text to the schema limit. Full evidence stays in `sides`; only the summary is shortened."""
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


class ConflictDetector:
    def __init__(self, lex: Lexicon, registry: EvidenceRegistry, messages: list[Message]) -> None:
        self.lex = lex
        self.reg = registry
        self.msg_index = {m.id: m.index for m in messages}
        self.msg_by_id = {m.id: m for m in messages}

    def _side(self, f: Finding, value: str) -> ConflictSide:
        ev = self.reg.get(f.evidence_ids[0])
        assert ev is not None
        return ConflictSide(evidence_id=ev.id, message_id=ev.message_id, value=value)

    def _msg_of(self, f: Finding) -> str:
        ev = self.reg.get(f.evidence_ids[0])
        return ev.message_id if ev else ""

    def detect(self, findings: list[Finding]) -> list[tuple[Finding, list[Finding]]]:
        """Return (conflict finding, involved findings) pairs."""
        firm = [f for f in findings if f.status == FindingStatus.confirmed and f.evidence_ids and f.source == FindingSource.rules]
        groups: dict[str, list[tuple[Finding, str]]] = {}

        for f in firm:
            if f.slot in ("budget", "deadline", "page_scope", "stack") and f.polarity == Polarity.include and f.value:
                groups.setdefault(f.slot, []).append((f, f.value))
            elif f.slot and f.slot.startswith("responsibility:") and f.value:
                groups.setdefault(f.slot, []).append((f, f.value))
            if f.type in (FindingType.deliverable, FindingType.feature, FindingType.constraint) and f.category in (None, "technical", "integration"):
                groups.setdefault(f"polarity:{f.type.value}:{f.title}", []).append((f, f.polarity.value))

        # Platform: aggregate values per evidence clause, keeping the "only" flag.
        per_clause: dict[str, list[Finding]] = {}
        for f in firm:
            if f.slot == "platform" and f.polarity == Polarity.include:
                per_clause.setdefault(f.evidence_ids[0], []).append(f)
        for fs in per_clause.values():
            vals = sorted({(x.value or "").removeprefix("only:") for x in fs})
            exclusive = any((x.value or "").startswith("only:") for x in fs)
            groups.setdefault("platform", []).append((fs[0], ("only:" if exclusive else "") + "+".join(vals)))

        conflicts: list[tuple[Finding, list[Finding]]] = []
        for slot, members in groups.items():
            pairs = [(x, y) for x, y in combinations(members, 2)
                     if x[0].evidence_ids[0] != y[0].evidence_ids[0] and incompatible(slot, x[1], y[1])]
            if not pairs:
                continue
            involved: list[tuple[Finding, str]] = []
            for x, y in pairs:
                for item in (x, y):
                    if all(item[0] is not i[0] for i in involved):
                        involved.append(item)
            involved.sort(key=lambda it: self.msg_index.get(self._msg_of(it[0]), 0))
            conflicts.append(self._make(slot, involved))
        return conflicts

    def _make(self, slot: str, involved: list[tuple[Finding, str]]) -> tuple[Finding, list[Finding]]:
        sides = [self._side(f, v) for f, v in involved]
        latest = involved[-1][0]
        latest_msg = self.msg_by_id.get(self._msg_of(latest))
        suggested = sides[-1].evidence_id if latest_msg and self.lex.supersede.search(latest_msg.text) else None
        if slot.startswith("polarity:"):
            label = involved[0][0].title
            title = f"Conflicting statements: {label} requested and excluded"
            sev = Severity.high if involved[0][0].type == FindingType.deliverable else Severity.medium
        elif slot.startswith("responsibility:"):
            item = slot.split(":", 1)[1]
            title = f"Conflicting responsibility for {item}"
            sev = Severity.medium
        else:
            # Distinct values only: repeated restatements of the same value add nothing to the title.
            distinct = list(dict.fromkeys(f.matched_terms[0] if f.matched_terms else v for f, v in involved))
            values = " vs ".join(distinct[:6]) + (f" (+{len(distinct) - 6} more)" if len(distinct) > 6 else "")
            title = f"Conflicting {SLOT_LABELS.get(slot, slot)}: {values}"
            sev = Severity.high if slot in ("budget", "deadline", "platform", "stack") else Severity.medium
        rationale = "Firm statements in " + ", ".join(dict.fromkeys(s.message_id for s in sides)) + " are incompatible."
        if suggested:
            rationale += " The latest message reads like a correction, but the client must confirm."
        conflict = Finding(
            id="", type=FindingType.conflict, status=FindingStatus.conflict, severity=sev, title=_clip(title, 500),
            statement=_clip(" / ".join(f'"{f.statement}"' for f, _ in involved), 4000), category=slot.split(":")[0], slot=slot,
            evidence_ids=[s.evidence_id for s in sides], rationale=rationale, source=FindingSource.rules,
            conflict=ConflictDetail(slot=slot, sides=sides, suggested_evidence_id=suggested),
            related_finding_ids=[],  # filled after IDs are assigned
            matched_terms=[], value=None,
        )
        return conflict, [f for f, _ in involved]
