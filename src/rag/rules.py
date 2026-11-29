"""Shared engine of the guided flows (classification FR-C, access-and-benefit-sharing checklist FR-H1).

Every statement shown to the user is a `Rule`: our plain-English sentence, plus the document, PDF page and a
short verbatim quote it rests on. A rule is used only if its quote is found in a chunk of that page (FR-C3);
otherwise it is `to_verify` and left out. No language model is involved.
"""
from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

from src.ingestion.registry import document_notices
from src.rag.citations import citation_objects
from src.rag.prompt import DISCLAIMER

LEAD_CHARS = 60    # characters of context shown before the supporting quote


@dataclass(frozen=True)
class Rule:
    text: str
    doc_id: str
    page: int
    quote: str


class NeedAnswer(Exception):
    def __init__(self, question: str):
        super().__init__(question)
        self.question = question


def opt(value: str, label: str) -> dict:
    return {"id": value, "label": label}


def asker(answers: dict[str, str]) -> Callable[[str], str]:
    """ask(question_id) returns the answer, or raises NeedAnswer so the question is put to the user."""
    def ask(question: str) -> str:
        if question not in answers:
            raise NeedAnswer(question)
        return answers[question]
    return ask


def normalise(text: str) -> str:
    text = text.translate(str.maketrans({"“": '"', "”": '"', "‘": "'", "’": "'"}))
    return re.sub(r"\s+", " ", text).strip().lower()


def verify_rules(chunks: list[dict], rules: dict[str, Rule]) -> dict[str, dict]:
    """rule id -> the chunk that contains its quote on its page. Rules without one are to_verify (FR-C3)."""
    by_page: dict[tuple, list[dict]] = {}
    for c in chunks:
        by_page.setdefault((c.get("doc_id"), c.get("page")), []).append(c)
    found = {}
    for rule_id, rule in rules.items():
        wanted = normalise(rule.quote)
        hit = next((c for c in by_page.get((rule.doc_id, rule.page), []) if wanted in normalise(c["text"])), None)
        if hit is not None:
            found[rule_id] = hit
    return found


def passage_around(chunk: dict, quote: str) -> dict:
    """The chunk with its text starting shortly before the quote, so the source panel shows the supporting
    sentence rather than whatever the chunk begins with."""
    text = " ".join(chunk["text"].split())
    at = normalise(text).find(normalise(quote))
    if at <= LEAD_CHARS:
        return {**chunk, "text": text}
    start = text.rfind(" ", 0, at - LEAD_CHARS) + 1
    return {**chunk, "text": "… " + text[start:]}


def check_answers(answers: dict, questions: dict) -> dict[str, str]:
    for key, value in answers.items():
        if key not in questions:
            raise ValueError(f"unknown question {key!r}")
        allowed = [o["id"] for o in questions[key]["options"]]
        if value not in allowed:
            raise ValueError(f"answer to {key!r} must be one of {allowed}")
    return dict(answers)


def empty_reply(status: str, **extra) -> dict:
    return {"status": status, "next_question": None, "category": None, "statements": [], "citations": [],
            "notices": [], "reason": "", "disclaimer": DISCLAIMER, "escalation": None, "pointers": [], **extra}


def need_more(question: str, questions: dict) -> dict:
    return empty_reply("need_more", next_question={"id": question, **questions[question]})


def cited_reply(status: str, sections: tuple, rules: dict[str, Rule], verified: dict[str, dict], **extra) -> dict:
    """`sections` is ((topic, rule ids), ...). Unverified rules are left out; each cited page is listed once."""
    statements, cited, chunks = [], [], []
    for topic, ids in sections:
        for rule_id in ids:
            if rule_id not in verified:
                continue                                   # to_verify: never shown
            rule = rules[rule_id]
            statements.append({"topic": topic, "text": rule.text, "doc_id": rule.doc_id, "page": rule.page})
            if (rule.doc_id, rule.page) not in cited:
                cited.append((rule.doc_id, rule.page))
                chunks.append(passage_around(verified[rule_id], rule.quote))
    notices = document_notices()
    docs = dict.fromkeys(d for d, _ in cited)
    return empty_reply(status, statements=statements, citations=citation_objects(cited, chunks),
                       notices=[notices[d] for d in docs if d in notices], **extra)
