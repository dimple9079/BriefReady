"""Markdown and PDF export of a verified brief."""

from __future__ import annotations

import re
from pathlib import Path

from fpdf import FPDF

from app.engines.brief import render_markdown
from app.schemas.brief import Brief

FONTS = Path(__file__).resolve().parents[1] / "assets" / "fonts"
SAFE_NAME = re.compile(r"[^A-Za-z0-9_\-]+")
# Devanagari (U+0900-U+097F) and Devanagari Extended (U+A8E0-U+A8FF). DejaVu Sans has no glyphs for these,
# so Noto Sans Devanagari is registered as a fallback font, and HarfBuzz shaping (conjuncts, matra placement)
# is switched on only when the brief actually contains Devanagari, keeping Latin-only exports fast. (D-029)
DEVANAGARI = re.compile(r"[\u0900-\u097F\uA8E0-\uA8FF]")


def safe_filename(name: str | None, ext: str) -> str:
    base = SAFE_NAME.sub("-", (name or "briefready-brief").strip()).strip("-")[:80] or "briefready-brief"
    return f"{base}.{ext}"


def to_markdown(brief: Brief) -> str:
    return render_markdown(brief)


def _plain(text: str) -> str:
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"(?<!\w)_(.+?)_(?!\w)", r"\1", text)
    return text.replace("`", "")


def to_pdf(brief: Brief) -> bytes:
    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_font("DejaVu", "", str(FONTS / "DejaVuSans.ttf"))
    pdf.add_font("DejaVu", "B", str(FONTS / "DejaVuSans-Bold.ttf"))
    markdown = render_markdown(brief)
    if DEVANAGARI.search(markdown):
        pdf.add_font("NotoDeva", "", str(FONTS / "NotoSansDevanagari-Regular.ttf"))
        pdf.add_font("NotoDeva", "B", str(FONTS / "NotoSansDevanagari-Bold.ttf"))
        pdf.set_fallback_fonts(["NotoDeva"], exact_match=False)
        try:
            pdf.set_text_shaping(True)
        except Exception:  # uharfbuzz missing: glyphs still render via the fallback font, unshaped
            pass
    pdf.set_title(f"{brief.project_name or 'Project'} - Verified Brief")
    pdf.set_creator("BriefReady")
    pdf.add_page()
    width = pdf.w - pdf.l_margin - pdf.r_margin
    for line in markdown.splitlines():
        if not line.strip():
            pdf.ln(2)
            continue
        if line.startswith("# "):
            pdf.set_font("DejaVu", "B", 17)
            pdf.multi_cell(width, 9, _plain(line[2:]), new_x="LMARGIN", new_y="NEXT", align="L")
        elif line.startswith("## "):
            pdf.ln(2)
            pdf.set_font("DejaVu", "B", 13)
            pdf.set_text_color(30, 60, 120)
            pdf.multi_cell(width, 7, _plain(line[3:]), new_x="LMARGIN", new_y="NEXT", align="L")
            pdf.set_text_color(0, 0, 0)
        elif line.startswith("### "):
            pdf.set_font("DejaVu", "B", 11)
            pdf.multi_cell(width, 6, _plain(line[4:]), new_x="LMARGIN", new_y="NEXT", align="L")
        elif line.startswith("- "):
            pdf.set_font("DejaVu", "", 10)
            pdf.set_x(pdf.l_margin + 4)
            pdf.multi_cell(width - 4, 5.2, "• " + _plain(line[2:]), new_x="LMARGIN", new_y="NEXT", align="L")
        else:
            pdf.set_font("DejaVu", "", 10)
            pdf.multi_cell(width, 5.2, _plain(line), new_x="LMARGIN", new_y="NEXT", align="L")
    return bytes(pdf.output())
