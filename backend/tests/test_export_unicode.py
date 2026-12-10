"""PDF export of Devanagari / Hinglish content (Phase 3, D-029)."""

from app.schemas.analysis import AnalysisSnapshot, Tone
from app.services.analysis_service import build_brief
from app.services.export_service import to_pdf

from .conftest import analyze_sync


def _brief(raw: str, name: str):
    r = analyze_sync(raw, project_type="website", project_name=name)
    return build_brief(AnalysisSnapshot.model_validate(r.model_dump(mode="json")), Tone.formal).brief


def test_devanagari_uses_the_noto_fallback_font():
    pdf = to_pdf(_brief("Priya: हमें एक वेबसाइट चाहिए। Logo hum denge.", "शर्मा बेकरी"))
    assert pdf.startswith(b"%PDF") and b"NotoSansDevanagari" in pdf


def test_latin_hinglish_pdf_does_not_embed_devanagari_font():
    pdf = to_pdf(_brief("Priya: Website chahiye. Logo hum denge.", "Sharma Bakery"))
    assert pdf.startswith(b"%PDF") and b"NotoSansDevanagari" not in pdf
