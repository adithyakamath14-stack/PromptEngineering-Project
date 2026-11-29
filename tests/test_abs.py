"""Access-and-benefit-sharing checklist (SRS FR-H1). Run: python -m pytest -q"""
import pytest

from src.rag import abs_helper as A
from src.rag.rules import NeedAnswer, verify_rules
from src.retrieval.corpus import CHUNKS, load_chunks

VERIFIED = verify_rules([
    {"chunk_id": k, "doc_id": r.doc_id, "page": r.page, "text": f"... {r.quote} ...", "section": "",
     "title": r.doc_id, "authority": "", "jurisdiction": "IN", "date": "", "url": "https://example.org"}
    for k, r in A.R.items()], A.R)


def run(**answers):
    return A.checklist(answers, VERIFIED)


def texts(out):
    return " ".join(s["text"] for s in out["statements"])


def every_path(answers=None):
    answers = answers or {}
    try:
        yield answers, A.decide(answers)
    except NeedAnswer as need:
        for option in A.QUESTIONS[need.question]["options"]:
            yield from every_path({**answers, need.question: option["id"]})


def test_every_path_ends_in_a_cited_checklist_or_a_reason():
    paths = list(every_path())
    assert len(paths) > 15
    for answers, outcome in paths:
        out = A.checklist(answers, VERIFIED)
        if outcome.duty:
            assert out["status"] == "checklist" and out["statements"], answers
            cited = {(c["doc_id"], c["page"]) for c in out["citations"]}
            assert all((s["doc_id"], s["page"]) in cited for s in out["statements"]), answers
        else:
            assert out["status"] == "cannot_determine" and out["escalation"] and not out["statements"], answers


@pytest.mark.parametrize("answers,forms", [
    (dict(who="foreign", purpose="research"), ["Form 1"]),
    (dict(who="foreign", purpose="commercial"), ["Form 2"]),
    (dict(who="foreign", purpose="ipr"), ["Form 7"]),
    (dict(who="indian", purpose="ipr"), ["Form 8", "Form 9"]),
    (dict(who="indian", purpose="transfer"), ["Form 3"]),
    (dict(who="indian", purpose="commercial", resource="wild"), ["Form B", "Form A"]),
    (dict(who="indian", purpose="commercial", resource="cultivated"), ["Form 11A"]),
])
def test_forms_follow_the_answers(answers, forms):
    out = run(**answers)
    assert out["status"] == "checklist"
    assert all(f in texts(out) for f in forms)


def test_foreign_and_indian_applicants_get_different_ipr_forms():
    assert "Form 8" not in texts(run(who="foreign", purpose="ipr"))
    assert "Form 7" not in texts(run(who="indian", purpose="ipr"))


def test_cultivated_plants_need_a_certificate_of_origin():
    out = run(who="indian", purpose="commercial", resource="cultivated")
    assert "certificate of origin" in texts(out) and "Form B" not in texts(out)


def test_practitioner_ipr_carries_a_caveat():
    assert "Check with the Authority" in run(who="practitioner", purpose="ipr")["reason"]


def test_unverified_duty_means_cannot_determine():
    verified = {k: v for k, v in VERIFIED.items() if k != "s7"}
    out = A.checklist({"who": "indian", "purpose": "commercial", "resource": "wild"}, verified)
    assert out["status"] == "cannot_determine" and "could not be verified" in out["reason"]


def test_questions_come_one_at_a_time_and_bad_input_is_rejected():
    assert run()["next_question"]["id"] == "who"
    assert run(who="indian", purpose="commercial")["next_question"]["id"] == "resource"
    with pytest.raises(ValueError):
        run(who="indian", purpose="sell")


@pytest.mark.skipif(not CHUNKS.exists(), reason="needs data/processed/chunks.jsonl")
def test_every_rule_is_verified_against_the_real_documents():
    assert sorted(set(A.R) - set(verify_rules(load_chunks(), A.R))) == []


@pytest.mark.skipif(not CHUNKS.exists(), reason="needs data/processed/chunks.jsonl")
def test_substituted_biodiversity_rule_is_not_indexed():
    old = [c for c in load_chunks() if c["doc_id"] == "BD-002" and (c["section"] == "Rule 19" or c["page"] == 80)]
    assert old == []
