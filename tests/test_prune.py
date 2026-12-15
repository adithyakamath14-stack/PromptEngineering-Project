"""Phase 2: sentence splitter and embed pruner (src/rag/prune.py). The splitter cases are real text from
data/processed/chunks.jsonl (chunk id in each comment). The encoder is a fake: no model is loaded."""
import numpy as np
import pytest

from src.rag import prune as PR
from src.rag.prune import split_sentences


# --- splitter: real chunk text ----------------------------------------------------------------------------------
def test_split_amendment_footnotes_keep_s_and_wef():                 # IP-001_p64_c5
    text = ("2. Subs. by Act 38 of 2002, s. 61 for sub-section (3) (w.e.f. 20-5-2003). 3. Subs. by Act 15 of 2005, "
            "s. 71, for “the complete specification” (w.e.f. 1-1-2005).")
    assert split_sentences(text) == [
        "2. Subs. by Act 38 of 2002, s. 61 for sub-section (3) (w.e.f. 20-5-2003).",
        "3. Subs. by Act 15 of 2005, s. 71, for “the complete specification” (w.e.f. 1-1-2005)."]


def test_split_numbered_paragraphs_keep_their_number():              # AYUSH-002_p574_c1
    text = ("14.8. Starting materials shall be purchased only from the approved suppliers and, where possible, "
            "directly from the producer. It is also recommended that the specifications established by the "
            "manufacturer for the starting materials be discussed with the suppliers.")
    out = split_sentences(text)
    assert len(out) == 2 and out[0].startswith("14.8. Starting") and out[1].startswith("It is also")


def test_no_split_after_viz_and_etc():                                 # COS-001_p65_c2
    text = ("Note III: This schedule specifies equipment and space required for certain categories of cosmetics "
            "only. There are other cosmetics items, viz. Attars, perfumes, etc., which are not covered in the above "
            "categories.")
    out = split_sentences(text)
    assert out[1] == ("There are other cosmetics items, viz. Attars, perfumes, etc., which are not covered in the "
                      "above categories.")


def test_no_split_after_sec_pt_and_p():                                # AYUSH-001_p6_c4
    text = ("No. ADM/Law/117(74), dated the 20th July, 1968, Gazette of India, PT. III, Sec. 3, p. 128. The Act is "
            "extended to Dadra and Nagar Haveli by Reg. 6 of 1963, s. 2 and Sch. I; to Pondicherry by Reg. 7 of "
            "1963, s. 3 and the Sch. I.")
    out = split_sentences(text)
    assert out[0] == "No. ADM/Law/117(74), dated the 20th July, 1968, Gazette of India, PT. III, Sec. 3, p. 128."
    assert out[1] == "The Act is extended to Dadra and Nagar Haveli by Reg. 6 of 1963, s. 2 and Sch. I;"


def test_no_split_after_no():                                          # IP-003_p9_c3
    text = ("23. The directions given in circular No. 1 of 2012 by CGPDTM should be strictly followed, which is "
            "reproduced herein below:")
    assert split_sentences(text) == [text]


def test_no_split_after_eg_and_ie():                                   # AYUSH-002_p377_c2, AYUSH-002_p370_c1
    eg = ("where special storage conditions are required (e.g. temperature, humidity), these shall be provided, "
          "checked and monitored.")
    ie = "(5x10 raised to the power of ten) i.e. platelets per unit from a unit of 350 ml."
    assert split_sentences(eg) == [eg]
    assert split_sentences(ie) == [ie]


def test_no_split_after_cl_or_lowercase_viz():                          # AYUSH-001_p7_c3, COS-001_p43_c1
    cl = "4. Cl. (a) was re-lettered as cl. (aa) and subs. by Act 13 of 1964, s. 2 (w.e.f. 15-9-1964)."
    viz = ("(e) Documents relating to the constitution of the firm viz. partnership-deed, memorandum and article "
           "of association etc.")
    assert split_sentences(cl) == [cl]
    assert split_sentences(viz) == [viz]


def test_split_on_semicolons_keeps_clause_labels():                    # IP-013_p32_c2
    text = ("(vii) the manner for arranging production and sale of the seed under clause (e) of sub-section (2) of "
            "section 8; (viii) the orders by the Authority or the Registrar as to costs under clause (b) of "
            "section 11;")
    out = split_sentences(text)
    assert [s[:6] for s in out] == ["(vii) ", "(viii)"]


def test_proviso_after_colon_stays_with_its_rule():                     # AYUSH-001_p25_c2
    text = ("(c) any drug deemed to be spurious under section 17B, but not being a drug referred to in clause (a) "
            "shall be punishable with imprisonment for a term which shall [not less than seven years]: Provided "
            "that the Court may, for any adequate and special reasons to be recorded in the judgment, impose a "
            "sentence of imprisonment for a term of [less than seven years]; (d) any drug")
    out = split_sentences(text)
    assert len(out) == 2 and "Provided that the Court" in out[0] and out[1] == "(d) any drug"


def test_heading_with_em_dash_is_one_sentence():                        # AYUSH-002_p96_c1
    text = ("Explanation.—The term 'New Homoeopathic medicine' in this rule shall have the same meaning as in rule "
            "30AA. [85D. Form of licence to manufacture Homoeopathic medicines.— Licence for manufacturer of "
            "Homoeopathic medicines is a license to manufacture.")
    out = split_sentences(text)
    assert out[0].startswith("Explanation.—The term") and out[1].startswith("[85D. Form of licence")


def test_split_line_breaks_and_empty():
    assert split_sentences("") == []
    assert split_sentences("First line of the passage\nSecond line of the passage") == [
        "First line of the passage", "Second line of the passage"]


def test_split_whole_corpus_loses_no_words():
    from src.retrieval.corpus import load_chunks
    for c in load_chunks()[:400]:
        assert " ".join(split_sentences(c["text"])).split() == c["text"].split()


# --- protection rules -------------------------------------------------------------------------------------------
@pytest.mark.parametrize("s", ["Provided that the Court may impose a lower fine.", "subject to the provisions of "
                               "section 6, a person may apply.", "except with the previous approval of the NBA",
                               "unless the licence is renewed", "Notwithstanding anything in this Act,",
                               "Explanation.—For the purposes of this section"])
def test_proviso_words(s):
    assert PR.is_proviso(s)


def test_heading_patterns():
    assert PR.is_heading("153. Information relating to Patents.—A person may apply.")
    assert PR.is_heading("Rule 123 Manner of advertisement of an application")
    assert PR.is_heading("[10A. Forfeiture.—Where any person has been convicted")
    assert not PR.is_heading("The applicant shall pay the fee.")


def test_question_numbers_match_whole_references():
    nums = PR.question_numbers("What does Section 3(p) of the Patents Act say?")
    assert nums == ["3(p)"]
    assert PR.has_number("(p) an invention which, in effect, is traditional knowledge; see section 3(p).", nums)
    assert not PR.has_number("Section 3(j) excludes plants and animals.", nums)
    assert not PR.has_number("Rule 13 applies.", PR.question_numbers("Rule 3"))


# --- pruning with a fake encoder ---------------------------------------------------------------------------------
VOCAB = ["patent", "biological", "nba", "approval", "fee", "court", "advertisement", "label", "penalty"]


class FakeEncoder:
    """Bag of VOCAB words plus a small extra dimension (keeps vectors non-zero), normalised."""

    def encode(self, texts, normalize_embeddings=True, convert_to_numpy=True):
        out = []
        for t in texts:
            v = np.array([t.lower().count(w) for w in VOCAB] + [0.1], dtype=float)
            out.append(v / np.linalg.norm(v))
        return np.array(out)


def passage(text, page=1, cid="X_p1_c1", **kw):
    return {"chunk_id": cid, "doc_id": "IP-001", "page": page, "section": "Section 6", "text": text, **kw}


def run(question, passages, **kw):
    return PR.prune(question, passages, encoder=FakeEncoder(), query_prefix="", tokens=lambda t: len(t.split()),
                    **kw)


def test_prune_keeps_relevant_sentences_and_identity():
    p = passage("A patent application needs NBA approval for biological material. The fee is paid in cash at the "
                "counter. The office opens at ten in the morning.")
    out, stats = run("Do I need NBA approval for a patent on biological material?", [p], threshold=0.6)
    (r,) = out
    assert (r["doc_id"], r["page"], r["section"], r["chunk_id"]) == ("IP-001", 1, "Section 6", "X_p1_c1")
    assert r["text"].startswith("A patent application needs NBA approval") and "ten in the morning" not in r["text"]
    assert r["text_full"] == p["text"] and r["kept_sentences"] == [0]
    assert stats["tokens_after"] < stats["tokens_before"] and not stats["valve"]


def test_best_sentence_is_always_kept_so_no_page_disappears():
    ps = [passage("The office opens at ten. Visitors sign the register at the gate.", page=4, cid="a"),
          passage("A patent needs NBA approval. Nothing else is said here at all.", page=9, cid="b")]
    out, _ = run("patent NBA approval", ps, threshold=0.99, max_cut=1.0)
    assert [(r["doc_id"], r["page"]) for r in out] == [("IP-001", 4), ("IP-001", 9)]
    assert all(r["text"].strip(" …") for r in out)


def test_proviso_after_a_kept_sentence_is_kept():
    p = passage("The court shall impose a penalty of one year. The registry is on the second floor. Provided that "
                "the term may be less for special reasons recorded in writing.")
    out, stats = run("What penalty can the court impose?", [p], threshold=0.5)
    assert out[0]["kept_sentences"] == [0, 2] and "Provided that" in out[0]["text"]
    assert stats["fired"]["proviso"] == 1


def test_proviso_anywhere_in_the_passage_is_kept():
    p = passage("The registry is on the second floor of the building. Unless closed, visitors may enter quietly. "
                "The court shall impose a penalty of one year. The canteen sells tea.")
    out, stats = run("What penalty can the court impose?", [p], threshold=0.5)
    assert out[0]["kept_sentences"] == [1, 2] and stats["fired"]["proviso"] == 1


def test_list_items_after_a_kept_sentence_are_kept():   # shape of EU-001_p3 (Article 16a conditions)
    p = passage("A simplified patent approval procedure applies to herbal products that fulfil these criteria: "
                "(a) they have indications for use without a doctor; (b) they are exclusively for administration in a "
                "specified strength; (c) they are an oral, external or inhalation preparation; The room has chairs. "
                "(d) chairs are blue;")
    out, stats = run("What is the patent approval procedure?", [p], threshold=0.6)
    assert out[0]["kept_sentences"] == [0, 1, 2] and stats["fired"]["list"] == 2
    assert "(c) they are an oral" in out[0]["text"] and "chairs are blue" not in out[0]["text"]


def test_heading_sentence_is_kept():
    p = passage("153. Information relating to registers.—A person may ask the office for copies. The fee for a "
                "patent copy is set out in the First Schedule.")
    out, stats = run("What is the fee for a patent copy?", [p], threshold=0.5)
    assert out[0]["kept_sentences"] == [0, 1] and stats["fired"]["heading"] == 1


def test_sentence_with_question_number_is_kept():
    p = passage("A patent is granted for inventions. Clause 3(p) excludes traditional knowledge from the list. "
                "Clause 3(j) excludes plants and animals.")
    out, stats = run("Is a patent possible under section 3(p)?", [p], threshold=0.6)
    assert out[0]["kept_sentences"] == [0, 1] and stats["fired"]["number"] == 1


def test_safety_valve_sends_everything_when_too_much_would_go():
    long_text = "A patent office exists. " + " ".join(f"Room {i} has chairs and tables for visitors." for i in
                                                     range(30))
    p = passage(long_text)
    out, stats = run("patent", [p], threshold=0.5, max_cut=0.5)
    assert stats["valve"] and out == [p] and stats["cut"] == 0.0


def test_exempt_companion_passage_is_sent_whole():
    ps = [passage("A patent needs NBA approval. Rooms have chairs.", cid="hit"),
          passage("The certificate of origin is required. Cultivators are exempt.", cid="companion", page=10)]
    out, _ = run("patent NBA approval", ps, threshold=0.6, exempt={"companion"})
    assert out[1] is ps[1]


def test_full_text_restores_original_for_snippets():
    p = passage("A patent needs NBA approval. Rooms have chairs and tables in them.")
    out, _ = run("patent NBA approval", [p], threshold=0.6)
    (r,) = PR.full_text(out)
    assert r["text"] == p["text"] and "text_full" not in r and r["page"] == p["page"]


def test_settings_default_off(monkeypatch):
    for k in ("PRUNE_MODE", "PRUNE_EMBED_THRESHOLD", "PRUNE_MAX_CUT"):
        monkeypatch.delenv(k, raising=False)
    assert PR.settings() == {"mode": "off", "threshold": 0.7, "max_cut": 0.9}
    monkeypatch.setenv("PRUNE_MODE", "provence")
    with pytest.raises(ValueError):
        PR.settings()


def test_with_sentences_only_for_pruned_passages():
    pruned, _ = run("patent NBA approval", [passage("A patent needs NBA approval. Rooms have chairs and tables.",
                                                    page=1, cid="a"),
                                            passage("One sentence only about NBA approval.", page=2, cid="b"),
                                            passage("NBA approval first. Then the patent approval.", page=3, cid="c")],
                    threshold=0.6)
    cits = [{"doc_id": "IP-001", "page": p} for p in (1, 2, 7, 3)]
    out = PR.with_sentences(cits, pruned)
    assert out[0]["sentences"] == [{"text": "A patent needs NBA approval.", "sent": True},
                                   {"text": "Rooms have chairs and tables.", "sent": False}]
    assert "sentences" not in out[1] and "sentences" not in out[2]
    assert pruned[2]["kept_sentences"] == [0, 1] and "sentences" not in out[3]       # pruned, but nothing cut
    assert "sentences" not in PR.full_text(pruned)[0]


def test_rest_of_a_kept_clause_is_kept():                 # EU-001_p3: condition (e) goes on after "; "
    p = passage("A patent approval needs these conditions: (d) the period of use has elapsed; (e) the data on use "
                "are sufficient; in particular the product proves not to be harmful in use. The room has chairs.")
    out, stats = run("What does patent approval need?", [p], threshold=0.6)
    assert out[0]["kept_sentences"] == [0, 1, 2] and "not to be harmful" in out[0]["text"]
    assert PR.continues("(e) the data are sufficient;", "in particular the product")
    assert not PR.continues("The data are sufficient.", "in particular the product")
