"""Translation safety checks with a fake translator (SRS FR-M). Run: python -m pytest -q"""
import pytest

import src.rag.translate as T
from src.rag.generate import LLMUnavailable

ANSWER = ("Status note: This copy is old.\n\nRegistration lasts 10 years [IP-004 p.19]. A fee of 2,000 rupees applies "
          "[IP-005 p.66].\n\nSources and dates:\nIP-004 (2026-06-01)\nRules may have changed since these dates - "
          "verify the current status.")


def fake(monkeypatch, *replies):
    seen = []

    def translate(text, source, target):
        seen.append(text)
        reply = replies[min(len(seen), len(replies)) - 1]
        if isinstance(reply, Exception):
            raise reply
        return reply(text) if callable(reply) else reply

    monkeypatch.setattr(T, "translate", translate)
    return seen


def hindi(text):
    return text.replace("Registration lasts 10 years", "पंजीकरण 10 वर्ष तक रहता है").replace(
        "A fee of 2,000 rupees applies", "2,000 रुपये का शुल्क लगता है").replace("This copy is old.", "यह प्रति पुरानी है।")


def test_citations_and_status_note_prefix_never_reach_the_translator(monkeypatch):
    seen = fake(monkeypatch, hindi)
    out, ok = T.answer_to_hindi(ANSWER)
    assert ok and "[IP-004 p.19]" in out and "[IP-005 p.66]" in out
    assert out.startswith("Status note: यह प्रति पुरानी है।")
    assert "IP-004" not in seen[0] and "Status note" not in seen[0] and "Sources and dates" not in seen[0]
    assert "IP-004 (2026-06-01)" in out and T.HINDI["sources_end"] in out


@pytest.mark.parametrize("damage", [
    lambda t: hindi(t).replace("⟦0⟧", ""),                      # citation lost
    lambda t: hindi(t) + " ⟦0⟧",                                # citation repeated
    lambda t: hindi(t).replace("10", "दस"),                     # number lost
    lambda t: hindi(t).replace("2,000", "3,000"),               # number changed
    lambda t: t,                                                # not translated
])
def test_a_damaged_translation_is_not_shown(monkeypatch, damage):
    seen = fake(monkeypatch, damage)
    out, ok = T.answer_to_hindi(ANSWER)
    assert not ok and out == ANSWER and len(seen) == 2          # tried twice, then English


def test_second_attempt_can_succeed(monkeypatch):
    fake(monkeypatch, "गलत", hindi)
    assert T.answer_to_hindi(ANSWER)[1]


def test_outage_falls_back_to_english(monkeypatch):
    fake(monkeypatch, LLMUnavailable("down"))
    assert T.answer_to_hindi(ANSWER) == (ANSWER, False)


def test_devanagari_digits_and_comma_grouping_count_as_the_same_number():
    assert T.verify("fee 2,000 for 10 years ⟦0⟧", "10 साल के लिए शुल्क २००० ⟦0⟧") == ""


def test_unknown_language_and_provider(monkeypatch):
    with pytest.raises(ValueError):
        T.translate("x", "en", "fr")
    monkeypatch.setenv("TRANSLATOR", "bhashini")
    with pytest.raises(LLMUnavailable):
        T.translate("x", "en", "hi")
