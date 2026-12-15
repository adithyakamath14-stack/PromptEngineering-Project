"""FR-D: PDF product descriptions. PDFs are made in memory; no LLM, no network."""
import json
import logging

import pymupdf
import pytest

import backend.app.main as M
from src.ingestion import upload
from src.ingestion.upload import MAX_PAGES, MAX_PDF_BYTES, UploadError, read_pdf
from src.rag import classify, describe

TABLET = """Brand name: Zzexample (made-up)

Form: Oral tablet.

Composition: Our own proprietary blend of leaf extracts.

Intended use: For the treatment of mild indigestion. It is not an injection and contains no bhasma.

We believe the process is novel and may export it to Europe."""


def pdf(*pages: str, **save) -> bytes:
    doc = pymupdf.open()
    for text in pages:
        page = doc.new_page()
        if text:
            assert page.insert_textbox(pymupdf.Rect(60, 60, 540, 780), text, fontsize=11) >= 0
    return doc.tobytes(**save)


def lines(text: str):
    return describe.lines_of([text])


def option(text: str, question: str):
    return describe.suggestions(lines(text)).get(question, {}).get("option")


def send(client, data, version=None, content_type="application/pdf"):
    return client.post("/analyze", params={"consent_version": version or M.PRIVACY["version"]}, content=data,
                       headers={"Content-Type": content_type})


def test_read_pdf_keeps_pages_apart():
    pages = read_pdf(pdf(TABLET, "Second page about packaging of the tablet."))
    assert len(pages) == 2 and "indigestion" in pages[0] and "packaging" in pages[1]


@pytest.mark.parametrize("data, reason", [
    (b"hello, not a pdf", "not a PDF"),
    (b"%PDF-1.7\nbroken", "could not be read|No readable text"),
    (pdf(""), "No readable text"),
    (pdf(*["A page of text about a product."] * (MAX_PAGES + 1)), "limit is"),
    (pdf(TABLET, encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="secret", owner_pw="owner"), "password"),
])
def test_unreadable_files_are_refused_with_a_reason(data, reason):
    with pytest.raises(UploadError, match=reason):
        read_pdf(data)


def test_a_huge_text_is_refused(monkeypatch):
    monkeypatch.setattr(upload, "MAX_CHARS", 50)
    with pytest.raises(UploadError, match="too much text"):
        read_pdf(pdf(TABLET))


def test_wrapped_lines_are_joined_and_labels_start_new_items():
    got = [ln.text for ln in lines("Used for the treatment\nof indigestion.\nForm: Tablet\n- one item\n\nLast")]
    assert got == ["Used for the treatment of indigestion.", "Form: Tablet", "- one item", "Last"]


@pytest.mark.parametrize("text, question, expected", [
    ("For the treatment of indigestion.", "use", "treat"),
    ("A face wash for the skin.", "use", "beauty"),
    ("A health food product.", "use", "food"),
    ("A tonic that supports immunity.", "use", "health"),
    ("It does not treat or cure any disease. A shampoo.", "use", "beauty"),      # negated words do not count
    ("Not intended to diagnose, treat or cure. Supports stamina.", "use", "health"),
    ("A cream that cures a skin disease and improves complexion.", "use", None),  # two uses: nothing selected
    ("The seeds undergo heat treatment.", "use", None),
    ("Given as an injection.", "route", "yes"),
    ("Not an injection; an oral syrup.", "route", "no"),
    ("A classical formulation.", "basis", "exact"),
    ("Our own proprietary blend of extracts.", "basis", None),
    ("Contains swarna bhasma.", "food_excluded", "yes"),
    ("Contains no bhasma.", "food_excluded", None),
])
def test_suggestions(text, question, expected):
    assert option(text, question) == expected


def test_only_questions_of_the_classifier_with_valid_options_are_suggested():
    found = describe.suggestions(lines(TABLET.replace(". ", ".\n")))
    for question, item in found.items():
        allowed = [o["id"] for o in classify.QUESTIONS[question]["options"]]
        assert item["option"] is None or item["option"] in allowed
        assert item["evidence"] and all(e["page"] == 1 and e["text"] for e in item["evidence"])
    assert "schedule_e1" not in found and "cos_basis" not in found       # never guessed


def test_topics_quote_the_description_but_their_questions_do_not():
    out = describe.describe([TABLET], {})
    assert [t["id"] for t in out["topics"]] == ["claims", "biological", "patent", "brand", "export"]
    for topic in out["topics"]:
        assert topic["evidence"] and 0 < len(topic["question"]) <= 1000
        assert "zzexample" not in topic["question"].lower()
        assert topic["statements"] == [] and topic["citations"] == []        # nothing verified: nothing stated
    assert describe.describe(["The box is blue and square in shape."], {})["topics"] == []


def test_a_long_line_is_shortened_around_the_match():
    text = "word " * 200 + "this one cures things " + "more " * 200
    quoted = describe.quote(describe.Line(3, text), describe.CLAIM)
    assert quoted["page"] == 3 and "cures" in quoted["text"] and len(quoted["text"]) < 240


def test_analyze_keeps_nothing_from_the_file(client, caplog):
    with caplog.at_level(logging.INFO):
        r = send(client, pdf(TABLET))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["pages"] == 1 and body["suggestions"]["use"]["option"] == "treat" and body["disclaimer"]
    assert client.calls == []                                      # the answer pipeline (LLM) was not touched
    audit = client.audit.read_text(encoding="utf-8")
    [entry] = [json.loads(x) for x in audit.splitlines()]
    assert entry["endpoint"] == "/analyze" and entry["outcome"] == "analyzed" and "question" not in entry
    for secret in ("Zzexample", "indigestion", "tablet"):
        assert secret.lower() not in (audit + caplog.text).lower()


@pytest.mark.parametrize("version", ["an-older-version", ""])
def test_analyze_needs_consent(client, version):
    r = client.post("/analyze", params={"consent_version": version}, content=pdf(TABLET),
                    headers={"Content-Type": "application/pdf"})
    assert r.status_code == 403 and r.json()["error"] == "consent_required"


def test_analyze_refuses_other_content(client):
    assert send(client, pdf(TABLET), content_type="text/plain").status_code == 415
    bad = send(client, b"not a pdf")
    assert bad.status_code == 400 and bad.json()["error"] == "invalid_pdf"
    big = send(client, b"%PDF-" + b"0" * MAX_PDF_BYTES)
    assert big.status_code == 413 and "25 MB" in big.json()["message"]


def test_only_analyze_accepts_a_large_body(client):
    assert send(client, pdf(TABLET) + b" " * 40_000).status_code == 200
    r = client.post("/classify", content=b" " * 40_000, headers={"Content-Type": "application/json"})
    assert r.status_code == 413


def test_the_notice_says_the_pdf_is_not_sent_to_a_model():
    for language in ("en", "hi"):
        assert any("not sent to Google" in item
                   for section in M.PRIVACY["text"][language]["sections"] for item in section["items"])
