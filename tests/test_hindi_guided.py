"""Hindi for the guided flows and the PDF report (frontend/src/lib/hindi.json). Every fixed English string the
server can send must have a Hindi entry that keeps its numbers; a changed rule fails here until it is translated."""
import json

import pytest

from src.ingestion.registry import ROOT, document_notices
from src.rag import abs_helper, classify, describe, trust
from src.rag import translate as translation
from src.rag.prompt import DISCLAIMER
from src.rag.rules import NeedAnswer

HINDI = json.loads((ROOT / "frontend" / "src" / "lib" / "hindi.json").read_text(encoding="utf-8"))


def outcomes(module, answers=None):
    """Every end of a question tree."""
    answers = answers or {}
    try:
        yield module.decide(answers)
    except NeedAnswer as need:
        for option in module.QUESTIONS[need.question]["options"]:
            yield from outcomes(module, {**answers, need.question: option["id"]})


def server_strings() -> set[str]:
    out = {DISCLAIMER, trust.ESCALATION["cannot_determine"], classify.CANNOT, abs_helper.CANNOT}
    for module in (classify, abs_helper):
        out |= {rule.text for rule in module.R.values()}
        for question in module.QUESTIONS.values():
            out |= {question["text"], question["help"], *(o["label"] for o in question["options"])}
        for outcome in outcomes(module):
            out |= {outcome.reason, getattr(outcome, "note", "")}
    out |= set(classify.CATEGORIES.values())
    out |= {text for topic in describe.TOPICS for text in (topic.title, topic.note)}
    notices = document_notices()
    cited = {rule.doc_id for module in (classify, abs_helper) for rule in module.R.values()}
    out |= {notices[d] for d in cited if d in notices}
    return out - {""}


def test_every_server_string_has_hindi():
    missing = sorted(server_strings() - set(HINDI))
    assert not missing, missing


@pytest.mark.parametrize("english", sorted(server_strings() & set(HINDI)))
def test_hindi_is_hindi_and_keeps_the_numbers(english):
    hindi = HINDI[english]
    assert translation.is_hindi(hindi)
    lost = translation.numbers(english) - translation.numbers(hindi)
    assert not lost, f"numbers missing: {dict(lost)}"
