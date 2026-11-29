"""Product classification (SRS FR-C). Run: python -m pytest -q"""
import json

import pytest

from src.ingestion.registry import ROOT
from src.rag import classify as C
from src.retrieval.corpus import CHUNKS, load_chunks

CASES = json.loads((ROOT / "data" / "eval" / "classification_cases.json").read_text(encoding="utf-8"))
NOTICE_DOCS = {"DRG-001", "COS-001", "FOOD-001"}


def fake_chunks(rules=C.R):
    """One chunk per rule that contains exactly its quote, so the logic can be tested without the corpus."""
    return [{"chunk_id": k, "doc_id": r.doc_id, "page": r.page, "text": f"... {r.quote} ...", "section": "",
             "title": r.doc_id, "authority": "", "jurisdiction": "IN", "date": "", "url": "https://example.org"}
            for k, r in rules.items()]


VERIFIED = C.verify_rules(fake_chunks())


def every_path(answers=None):
    answers = answers or {}
    try:
        yield answers, C.decide(answers)
    except C.NeedAnswer as need:
        for option in C.QUESTIONS[need.question]["options"]:
            yield from every_path({**answers, need.question: option["id"]})


def test_at_least_ten_products_get_the_expected_result():
    assert len(CASES) >= 10
    for case in CASES:
        out = C.classify(case["answers"], VERIFIED)
        got = out["category"]["id"] if out["category"] else None
        assert got == case["expected"], case["case"]
        assert out["status"] == ("classified" if case["expected"] else "cannot_determine"), case["case"]


def test_every_path_ends_and_only_uses_known_rules_and_categories():
    paths = list(every_path())
    assert len(paths) > 20
    for answers, outcome in paths:
        assert outcome.category in (None, *C.CATEGORIES), answers
        assert outcome.category or outcome.reason, answers
        used = outcome.definition + outcome.requirements + outcome.ip
        assert set(used) <= set(C.R), answers
        assert not outcome.category or (outcome.definition and outcome.requirements), answers


def test_every_statement_has_a_citation():
    for case in CASES:
        out = C.classify(case["answers"], VERIFIED)
        cited = {(c["doc_id"], c["page"]) for c in out["citations"]}
        assert all((s["doc_id"], s["page"]) in cited for s in out["statements"]), case["case"]
        if out["category"]:
            assert {s["topic"] for s in out["statements"]} == {"definition", "requirements", "ip", "abs"}


def test_source_passage_shows_the_supporting_sentence():
    rule = C.R["phyto_def"]
    chunks = fake_chunks()
    for c in chunks:
        if c["chunk_id"] == "phyto_def":
            c["text"] = "unrelated words " * 60 + rule.quote + " and more"
    out = C.classify({"use": "treat", "route": "no", "basis": "fraction"}, C.verify_rules(chunks))
    page = next(c for c in out["citations"] if (c["doc_id"], c["page"]) == ("DRG-001", 6))
    assert rule.quote in page["snippet"]


def test_the_first_reply_is_the_first_question():
    out = C.classify({}, VERIFIED)
    assert out["status"] == "need_more" and out["next_question"]["id"] == "use" and not out["statements"]


def test_cannot_determine_says_where_to_turn():
    out = C.classify({"use": "unsure"}, VERIFIED)
    assert "licensing authority" in out["reason"] and out["category"] is None and not out["citations"]


def test_unverified_statement_is_left_out():
    verified = {k: v for k, v in VERIFIED.items() if k != "phyto_apply"}
    out = C.classify({"use": "treat", "route": "no", "basis": "fraction"}, verified)
    assert out["status"] == "classified"
    assert not any("CT-18" in s["text"] for s in out["statements"])


def test_category_without_a_verified_definition_is_not_given():
    verified = {k: v for k, v in VERIFIED.items() if k != "phyto_def"}
    out = C.classify({"use": "treat", "route": "no", "basis": "fraction"}, verified)
    assert out["status"] == "cannot_determine" and "could not be verified" in out["reason"]


def test_quote_must_be_on_the_cited_page():
    chunks = [{**c, "page": c["page"] + 1} for c in fake_chunks()]
    assert C.verify_rules(chunks) == {}


@pytest.mark.parametrize("answers", [{"colour": "green"}, {"use": "export"}])
def test_unknown_answers_rejected(answers):
    with pytest.raises(ValueError):
        C.classify(answers, VERIFIED)


@pytest.mark.skipif(not CHUNKS.exists(), reason="needs data/processed/chunks.jsonl")
def test_every_rule_is_verified_against_the_real_documents():
    chunks = load_chunks()
    verified = C.verify_rules(chunks)
    assert sorted(set(C.R) - set(verified)) == []
    notices = C.classify({"use": "treat", "route": "no", "basis": "fraction"}, verified)["notices"]
    assert any("New Drugs and Clinical Trials Rules" in n for n in notices)
