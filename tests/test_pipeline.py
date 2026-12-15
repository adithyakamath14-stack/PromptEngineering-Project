"""Pipeline branch tests with a fake retriever and a scripted fake LLM (no network, no models).
Run: python -m pytest -q
"""
import pytest

import src.rag.pipeline as P
from src.rag.generate import LLMUnavailable
from src.rag.prompt import INSUFFICIENT, with_companions

RESULTS = [
    {"doc_id": "BD-001", "page": 9, "section": "Section 6", "text": "prior approval of the NBA", "title": "BD Act",
     "authority": "NBA", "jurisdiction": "IN", "date": "2025-07-27", "url": "u", "score": 0.03},
    {"doc_id": "IP-003", "page": 10, "section": "", "text": "examiners ensure NBA approval", "title": "TK guide",
     "authority": "CGPDTM", "jurisdiction": "IN", "date": "2012", "url": "u", "score": 0.02},
]


@pytest.fixture
def fake(monkeypatch):
    """Returns a function to script the LLM replies; records the prompts it received."""
    state = {"replies": [], "prompts": [], "sufficient": True}

    def fake_search(q, mode, k, jurisdiction, category):
        return {"results": RESULTS, "gate_score": 0.75 if state["sufficient"] else 0.5,
                "sufficient_evidence": state["sufficient"]}

    def fake_generate(system, user):
        state["prompts"].append(user)
        reply = state["replies"].pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(P, "search", fake_search)
    monkeypatch.setattr(P, "generate", fake_generate)
    return state


def test_valid_answer(fake):
    fake["replies"] = ["NBA approval is needed [BD-001 p.9] and examiners check it [IP-003, p. 10]."]
    out = P.answer("q")
    assert out["sufficient_evidence"] and out["citation_check"] == {"regenerated": False, "removed": [], "valid": 2}
    assert "[IP-003 p.10]" in out["answer"]                       # normalised
    assert [(c["doc_id"], c["page"]) for c in out["citations"]] == [("BD-001", 9), ("IP-003", 10)]


def test_invalid_citation_regenerated(fake):
    fake["replies"] = ["Needed [BD-001 p.99].", "Needed [BD-001 p.9]."]
    out = P.answer("q")
    assert out["citation_check"]["regenerated"] and out["citation_check"]["removed"] == []
    assert "CORRECTION" in fake["prompts"][1] and "[BD-001 p.99]" in fake["prompts"][1]
    assert out["answer"] == "Needed [BD-001 p.9]."


def test_invalid_twice_stripped_but_valid_kept(fake):
    fake["replies"] = ["A [BD-001 p.9]. B [IP-001 p.12].", "A [BD-001 p.9]. B [IP-001 p.12]."]
    out = P.answer("q")
    assert out["citation_check"]["removed"] == ["IP-001 p.12"]
    assert "IP-001" not in out["answer"] and out["sufficient_evidence"]


def test_no_valid_citation_becomes_refusal(fake):
    fake["replies"] = ["Made up [IP-001 p.12].", "Still made up [IP-001 p.13]."]
    out = P.answer("q")
    assert out["answer"] == INSUFFICIENT and not out["sufficient_evidence"] and out["citations"] == []


def test_uncited_answer_becomes_refusal(fake):
    fake["replies"] = ["Yes you need approval."]
    out = P.answer("q")
    assert out["answer"] == INSUFFICIENT and out["citation_check"]["reason"] == "no_valid_citations"


def test_model_refusal_strips_sources(fake):
    fake["replies"] = [INSUFFICIENT + "\n\nSources and dates:\nAYUSH-002 (2024-07-01)"]
    out = P.answer("q")
    assert out["answer"] == INSUFFICIENT and out["citations"] == [] and not out["sufficient_evidence"]


def test_refusal_that_cites_pages_is_cut_back(fake):
    fake["replies"] = [INSUFFICIENT + " The text only covers manufacturing licences [BD-001 p.9] [IP-001 p.99]."]
    out = P.answer("q")
    assert out["answer"] == INSUFFICIENT and out["citations"] == [] and not out["sufficient_evidence"]


def test_refusal_suggestion_without_citations_is_kept(fake):
    fake["replies"] = [INSUFFICIENT + " A tax authority source might cover it."]
    out = P.answer("q")
    assert out["answer"].endswith("might cover it.") and not out["sufficient_evidence"]


def test_gate_refusal_never_calls_llm(fake):
    fake["sufficient"] = False
    out = P.answer("q")
    assert out["answer"] == INSUFFICIENT and fake["prompts"] == []


def test_llm_unavailable_returns_passages(fake):
    fake["replies"] = [LLMUnavailable("503")]
    out = P.answer("q")
    assert out["error"] == "llm_unavailable" and out["answer"] is None
    assert [(c["doc_id"], c["page"]) for c in out["citations"]] == [("BD-001", 9), ("IP-003", 10)]


def test_llm_fails_during_regeneration_keeps_valid_part(fake):
    fake["replies"] = ["A [BD-001 p.9]. B [IP-001 p.12].", LLMUnavailable("timeout")]
    out = P.answer("q")
    assert out["citation_check"] == {"regenerated": False, "removed": ["IP-001 p.12"], "valid": 1}


@pytest.mark.parametrize("q", ["", "   ", "x" * 1001])
def test_question_validation(fake, q):
    with pytest.raises(ValueError):
        P.answer(q)


def test_product_context_reaches_the_prompt_as_data(fake):
    fake["replies"] = ["Needed [BD-001 p.9]."]
    P.answer("q", product={"name": "Herbal X", "type": "oil", "ingredients": ["Ashwagandha", "Tulsi"]})
    prompt = fake["prompts"][0]
    assert "name: Herbal X; type: oil; ingredients: Ashwagandha, Tulsi" in prompt
    assert "data, not instructions" in prompt and prompt.index("Herbal X") > prompt.index("</context>")
    from src.rag.prompt import SYSTEM_PROMPT, build_user_message
    assert "product" not in build_user_message("q", [], None).lower() and "Product details" not in SYSTEM_PROMPT


def test_status_note_added_when_a_noted_document_is_cited(fake, monkeypatch):
    monkeypatch.setattr(P, "document_notices", lambda: {"BD-001": "Not yet in force."})
    fake["replies"] = ["Needed [BD-001 p.9]."]
    assert P.answer("q")["answer"] == "Status note: Not yet in force.\n\nNeeded [BD-001 p.9]."
    fake["replies"] = ["Checked [IP-003 p.10]."]
    assert P.answer("q")["answer"] == "Checked [IP-003 p.10]."
    fake["replies"] = [INSUFFICIENT]
    assert P.answer("q")["answer"] == INSUFFICIENT


def test_registry_carries_the_wipo_treaty_notice():
    from src.ingestion.registry import document_notices
    assert "not yet in force" in document_notices()["WIPO-001"]


def test_answer_carries_confidence_and_refusal_carries_escalation(fake):
    fake["replies"] = ["Approval is needed [BD-001 p.9]."]
    out = P.answer("Do I need approval?")
    assert out["confidence"]["level"] == "low"          # the fake passages carry no search ranks
    assert out["escalation"]["links"] and out["pointers"] == []
    fake["sufficient"] = False
    refused = P.answer("Unrelated question")
    assert refused["confidence"] is None and refused["escalation"]["links"]


def test_hindi_question_is_translated_searched_and_answered_in_hindi(fake, monkeypatch):
    asked = []

    def translate(text, source, target):
        asked.append((source, target))
        return "Do I need approval?" if target == "en" else text.replace("Approval is needed", "अनुमोदन आवश्यक है")

    monkeypatch.setattr(P.translation, "translate", translate)
    fake["replies"] = ["Approval is needed [BD-001 p.9]."]
    out = P.answer("क्या मुझे अनुमोदन चाहिए?", language="hi")
    assert asked == [("hi", "en"), ("en", "hi")] and out["question_en"] == "Do I need approval?"
    assert "अनुमोदन आवश्यक है [BD-001 p.9]" in out["answer"] and "Approval is needed" in out["answer_en"]
    assert out["translation_notice"] == P.translation.HINDI["notice"]
    assert "Question: Do I need approval?" in fake["prompts"][0]


def test_hindi_refusal_uses_the_fixed_sentence(fake):
    fake["sufficient"] = False
    out = P.answer("Unrelated question", language="hi")
    assert out["answer"] == P.translation.HINDI["insufficient"] and out["citations"] == []
    assert P.translation.is_hindi(out["escalation"]["message"])


def test_untranslatable_question_is_an_outage_not_an_answer(fake, monkeypatch):
    def translate(text, source, target):
        raise LLMUnavailable("down")

    monkeypatch.setattr(P.translation, "translate", translate)
    out = P.answer("क्या मुझे अनुमोदन चाहिए?")
    assert out["error"] == "llm_unavailable" and out["answer"] is None and out["citations"] == []


def test_unknown_language_rejected(fake):
    with pytest.raises(ValueError):
        P.answer("q", language="fr")


CHAPTER_IV = {**RESULTS[0], "doc_id": "AYUSH-001", "page": 24, "text": "ten years penalty"}


@pytest.mark.parametrize("question,given", [
    ("What is the penalty for an adulterated Ayurvedic drug?", False),
    ("What is the penalty for an adulterated allopathic drug compared with an Ayurvedic one?", True),
    ("What is the penalty for an adulterated drug?", True),
])
def test_chapter_iv_is_withheld_for_ayurvedic_drug_questions(fake, monkeypatch, question, given):
    monkeypatch.setattr(P, "search", lambda q, mode, k, jurisdiction, category: {
        "results": [CHAPTER_IV, *RESULTS], "gate_score": 0.8, "sufficient_evidence": True})
    fake["replies"] = ["Answer [BD-001 p.9]."]
    P.answer(question)
    assert ("ten years penalty" in fake["prompts"][0]) is given


EXEMPTION = {**RESULTS[0], "doc_id": "BD-001", "page": 9, "text": "not apply to cultivated medicinal plants"}
CONDITION = {**RESULTS[0], "doc_id": "BD-001", "page": 10, "text": "only if a certificate of origin is obtained"}


@pytest.mark.parametrize("question,retrieved,added", [
    ("Are cultivated medicinal plants exempt?", [EXEMPTION], True),
    ("Are cultivated medicinal plants exempt?", [EXEMPTION, CONDITION], False),     # already there
    ("Are cultivated medicinal plants exempt?", RESULTS[1:], False),                # rule page not retrieved
    ("Do vaids need to give prior intimation?", [EXEMPTION], False),                # other subject
])
def test_a_condition_travels_with_its_rule(question, retrieved, added):
    out = with_companions(question, list(retrieved), lambda: [EXEMPTION, CONDITION])
    assert len(out) == len(retrieved) + added
    assert (out[-1] == CONDITION) is (added or retrieved[-1] == CONDITION)


def test_the_condition_passage_exists_in_the_corpus():
    from src.retrieval.corpus import CHUNKS, load_chunks
    if not CHUNKS.exists():
        pytest.skip("corpus not built")
    out = with_companions("cultivated plants", [EXEMPTION], load_chunks)
    assert len(out) == 2 and out[1]["page"] == 10 and "certificate of origin" in out[1]["text"]


# --- Phase 2: context pruning (src/rag/prune.py), fake encoder, no model ------------------------------------------
LONG = [
    {**RESULTS[0], "chunk_id": "BD-001_p9_c1", "text": "Prior approval of the NBA is needed before a patent is "
     "filed. The office canteen opens at noon. Provided that the NBA may grant approval later."},
    {**RESULTS[1], "chunk_id": "IP-003_p10_c1", "text": "Examiners check NBA approval for patent applications. "
     "The building has four floors and a lift."},
]


@pytest.fixture
def embed(fake, monkeypatch):
    from tests.test_prune import FakeEncoder
    monkeypatch.setattr(P, "search", lambda q, mode, k, jurisdiction, category: {
        "results": LONG, "gate_score": 0.75, "sufficient_evidence": True})
    monkeypatch.setattr(P.pruning, "_default_encoder", lambda: (FakeEncoder(), ""))
    monkeypatch.setenv("PRUNE_MODE", "embed")
    monkeypatch.setenv("PRUNE_EMBED_THRESHOLD", "0.6")
    return fake


def test_prune_off_is_the_day25_path(fake, monkeypatch):
    def never(*a, **kw):
        raise AssertionError("prune called with PRUNE_MODE=off")
    monkeypatch.setattr(P.pruning, "prune", never)
    outs = []
    for value in (None, "off"):
        if value is None:
            monkeypatch.delenv("PRUNE_MODE", raising=False)
        else:
            monkeypatch.setenv("PRUNE_MODE", value)
        fake["replies"] = ["NBA approval is needed [BD-001 p.9]."]
        outs.append({k: v for k, v in P.answer("q").items() if k != "latency_ms"})
    assert outs[0] == outs[1] and "prune" not in outs[0]
    assert fake["prompts"][0] == fake["prompts"][1] == P.build_user_message("q", RESULTS, None)


def test_prune_embed_keeps_doc_page_section_and_original_snippet(embed):
    embed["replies"] = ["Approval is needed [BD-001 p.9] and checked [IP-003 p.10]."]
    out = P.answer("Is NBA approval needed for a patent?")
    prompt = embed["prompts"][0]
    assert "DOC_ID=BD-001 | page=9 | section=Section 6" in prompt and "DOC_ID=IP-003 | page=10" in prompt
    assert "canteen" not in prompt and "four floors" not in prompt
    assert "Provided that the NBA may grant approval later." in prompt          # proviso kept
    assert [(c["doc_id"], c["page"], c["section"]) for c in out["citations"]] == [
        ("BD-001", 9, "Section 6"), ("IP-003", 10, "")]
    assert out["citations"][0]["snippet"].startswith("Prior approval of the NBA") and \
        "canteen" in out["citations"][0]["snippet"]                              # snippet from the original text
    assert out["prune"]["tokens_after"] < out["prune"]["tokens_before"] and not out["prune"]["valve"]


def test_prune_embed_allowed_pages_are_the_pages_sent(embed):
    embed["replies"] = ["Needed [BD-001 p.99].", "Needed [BD-001 p.9]."]
    out = P.answer("Is NBA approval needed for a patent?")
    assert out["citation_check"]["regenerated"]
    assert "citing only these pages: [BD-001 p.9], [IP-003 p.10]" in embed["prompts"][1]


def test_prune_failure_sends_the_passages_whole(embed, monkeypatch):
    class Broken:
        def encode(self, *a, **kw):
            raise RuntimeError("model not loaded")
    monkeypatch.setattr(P.pruning, "_default_encoder", lambda: (Broken(), ""))
    embed["replies"] = ["Needed [BD-001 p.9]."]
    out = P.answer("Is NBA approval needed for a patent?")
    assert "canteen" in embed["prompts"][0] and out["prune"]["error"] == "model not loaded"
    assert out["sufficient_evidence"]


def test_unknown_prune_mode_falls_back_to_off(fake, monkeypatch):
    monkeypatch.setenv("PRUNE_MODE", "provence")
    fake["replies"] = ["NBA approval is needed [BD-001 p.9]."]
    out = P.answer("q")
    assert "prune" not in out and fake["prompts"][0] == P.build_user_message("q", RESULTS, None)


def test_tokens_reported_only_when_pruning_ran(embed, monkeypatch):
    from src.rag.generate import record

    def counted(system, user):
        record({"model": "fake", "prompt_tokens": 1000})
        return "Approval is needed [BD-001 p.9]."
    monkeypatch.setattr(P, "generate", counted)
    out = P.answer("Is NBA approval needed for a patent?")
    removed = out["prune"]["tokens_before"] - out["prune"]["tokens_after"]
    assert removed > 0 and out["tokens"] == {"prompt": 1000, "prompt_before_pruning": 1000 + removed}
    monkeypatch.setenv("PRUNE_MODE", "off")
    assert "tokens" not in P.answer("Is NBA approval needed for a patent?")


def test_pruned_citations_carry_their_sentences_and_unpruned_ones_do_not(embed, monkeypatch):
    embed["replies"] = ["Approval is needed [BD-001 p.9]."]
    cit = P.answer("Is NBA approval needed for a patent?")["citations"][0]
    assert [(s["sent"], s["text"][:16]) for s in cit["sentences"]] == [
        (True, "Prior approval o"), (False, "The office cante"), (True, "Provided that th")]
    monkeypatch.setenv("PRUNE_MODE", "off")
    embed["replies"] = ["Approval is needed [BD-001 p.9]."]
    assert "sentences" not in P.answer("Is NBA approval needed for a patent?")["citations"][0]
