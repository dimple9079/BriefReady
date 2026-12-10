"""Stages 1-2: input parsing, message identification, source preservation."""

from app.engines.parser import split_raw
from app.schemas.analysis import ConversationInput

from .conftest import analyze_sync


def test_single_message_preserved_exactly():
    raw = "  We need a website for my salon.  \n"
    r = analyze_sync(raw)
    assert len(r.messages) == 1
    m = r.messages[0]
    assert m.id == "m1" and m.text == "We need a website for my salon."
    assert raw[m.raw_start:m.raw_end] == m.text


def test_whatsapp_export_parsing_keeps_sender_timestamp_and_multiline():
    raw = ("[12/10/26, 9:05 AM] Priya: We need a website.\nIt should have a gallery.\n"
           "[12/10/26, 9:07 AM] Rahul: Budget is 30k.")
    r = analyze_sync(raw)
    assert [m.sender for m in r.messages] == ["Priya", "Rahul"]
    assert r.messages[0].timestamp == "12/10/26, 9:05 AM"
    assert r.messages[0].text == "We need a website.\nIt should have a gallery."
    for m in r.messages:
        assert raw[m.raw_start:m.raw_end] == m.text


def test_android_whatsapp_format():
    raw = "12/10/2026, 21:05 - Priya: Need an app\n12/10/2026, 21:06 - Priya: Android only"
    spans, fmt = split_raw(raw)
    assert fmt == "whatsapp" and len(spans) == 2


def test_numbered_messages():
    raw = "1. Need a logo\n2) Also a brochure\n3 - Budget 10k"
    r = analyze_sync(raw)
    assert [m.id for m in r.messages] == ["m1", "m2", "m3"]
    assert r.messages[1].text == "Also a brochure"


def test_structured_messages_keep_client_ids_and_order():
    r = analyze_sync(messages=[{"id": "a1", "text": "We need a website."}, {"text": "Budget 20k"}, {"id": "m1", "text": "Login chahiye"}])
    assert [m.id for m in r.messages] == ["a1", "m2", "m1"]
    assert [m.index for m in r.messages] == [0, 1, 2]


def test_paragraph_blocks():
    spans, fmt = split_raw("Hello, need a site.\n\nAlso a logo please.")
    assert fmt == "paragraphs" and len(spans) == 2


def test_validation_exactly_one_input():
    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        ConversationInput(raw_text="x", messages=[{"text": "y"}])
    with pytest.raises(ValidationError):
        ConversationInput()
    with pytest.raises(ValidationError):
        ConversationInput(messages=[{"id": "a", "text": "x"}, {"id": "a", "text": "y"}])


def test_hinglish_detection():
    r = analyze_sync("Mujhe ek website chahiye aur payment bhi hona chahiye")
    assert r.messages[0].language == "hinglish"
    assert r.language_detected == "hinglish"


def test_evidence_offsets_point_into_message():
    r = analyze_sync("[1/1/27, 10:00 AM] A: Hi there. We need a website with a blog.")
    msgs = {m.id: m for m in r.messages}
    for e in r.evidence:
        assert msgs[e.message_id].text[e.start:e.end] == e.quote
