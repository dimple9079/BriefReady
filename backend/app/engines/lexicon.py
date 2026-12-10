"""Loads the JSON lexicons once and pre-compiles whole-word patterns."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from app.core.config import get_settings


def phrase_regex(phrase: str) -> str:
    """Whole-word, case-insensitive regex for a lexicon phrase.

    Spaces match any run of whitespace, apostrophes match straight or curly forms.
    """
    parts = [re.escape(p) for p in phrase.strip().split()]
    body = r"\s+".join(parts).replace("'", "['’]")
    return rf"(?<![\w]){body}(?![\w])"


def compile_phrases(phrases: list[str]) -> re.Pattern[str]:
    ordered = sorted({p for p in phrases if p.strip()}, key=len, reverse=True)
    return re.compile("|".join(phrase_regex(p) for p in ordered), re.IGNORECASE)


@dataclass
class TermEntry:
    label: str
    pattern: re.Pattern[str]
    slot: str | None = None
    value: str | None = None


@dataclass
class VagueEntry:
    term: str
    aspect: str
    severity: str
    pattern: re.Pattern[str]
    question_formal: str
    question_short: str


@dataclass
class Slot:
    id: str
    label: str
    severity: str
    detect: list[re.Pattern[str]]
    question_formal: str
    question_short: str


@dataclass
class Lexicon:
    terms: dict[str, list[TermEntry]]
    responsibility_items: list[TermEntry]
    request: re.Pattern[str]
    hedge: re.Pattern[str]
    alternative: list[str]
    negation_forward: re.Pattern[str]
    negation_backward: re.Pattern[str]
    negation_exceptions: re.Pattern[str]
    supersede: re.Pattern[str]
    resp_client: re.Pattern[str]
    resp_developer: re.Pattern[str]
    hinglish_markers: set[str]
    vague: list[VagueEntry]
    slots: dict[str, Slot]
    project_types: dict[str, dict] = field(default_factory=dict)


def _load(path: Path) -> dict:
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def build_lexicon(directory: Path) -> Lexicon:
    terms_raw = _load(directory / "terms.json")
    cues = _load(directory / "cues.json")
    vague_raw = _load(directory / "vague_terms.json")
    proj = _load(directory / "project_types.json")

    terms: dict[str, list[TermEntry]] = {}
    for kind in ("deliverable", "feature", "technical"):
        terms[kind] = [
            TermEntry(label=e["label"], pattern=compile_phrases(e["patterns"]), slot=e.get("slot"), value=e.get("value"))
            for e in terms_raw[kind]
        ]
    items = [TermEntry(label=e["label"], pattern=compile_phrases(e["patterns"])) for e in terms_raw["responsibility_items"]]

    dq = vague_raw["default_question"]
    vague = []
    for e in vague_raw["terms"]:
        pat = re.compile(e["pattern"], re.IGNORECASE) if "pattern" in e else compile_phrases(e["variants"])
        q = e.get("question", dq)
        vague.append(VagueEntry(e["term"], e["aspect"], e["severity"], pat, q["formal"], q["short"]))

    slots = {
        sid: Slot(sid, s["label"], s["severity"], [re.compile(p, re.IGNORECASE) for p in s["detect"]],
                  s["question"]["formal"], s["question"]["short"])
        for sid, s in proj["slots"].items()
    }

    return Lexicon(
        terms=terms,
        responsibility_items=items,
        request=compile_phrases(cues["request_cues"]),
        hedge=compile_phrases(cues["hedge_cues"]),
        alternative=cues["alternative_cues"],
        negation_forward=compile_phrases(cues["negation_forward"]),
        negation_backward=compile_phrases(cues["negation_backward"]),
        negation_exceptions=compile_phrases(cues["negation_exceptions"]),
        supersede=compile_phrases(cues["supersede_cues"]),
        resp_client=compile_phrases(cues["responsibility_client"]),
        resp_developer=compile_phrases(cues["responsibility_developer"]),
        hinglish_markers={m.lower() for m in cues["hinglish_markers"]},
        vague=vague,
        slots=slots,
        project_types=proj["project_types"],
    )


@lru_cache
def get_lexicon() -> Lexicon:
    return build_lexicon(Path(get_settings().lexicon_dir))
