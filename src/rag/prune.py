"""Phase 2 (docs/PHASE2_PRUNING_LOG.md): context pruning before the Gemini call, to send fewer prompt tokens.

PRUNE_MODE=off (default) sends the retrieved passages unchanged (Day 25 behaviour). PRUNE_MODE=embed splits each
passage into sentences, scores every sentence against the question with the bge-small-en-v1.5 model that retrieval
already loads (no new model, D-P2-06) and drops the sentences below PRUNE_EMBED_THRESHOLD.

What is always kept (never pruned away):
  - the best-scoring sentence of each passage, so no retrieved page disappears: the pages sent are the pages that
    the citation post-check allows;
  - the heading sentence ("153. Information relating to Patents.—...", "Rule 123 ...", "Section 6 ...");
  - sentences that contain a number or section/rule reference from the question ("3(p)", "Rule 158", "2002");
  - every sentence with a proviso or exception ("Provided that", "subject to", "except", "unless",
    "notwithstanding", "Explanation");
  - list items ("(b) ...; (c) ...;") that follow a kept sentence, and the rest of a clause cut at "; " (it starts in
    lower case): the conditions of a kept rule stay with it (cutting the conditions of EU-001 Article 16a made
    Gemini refuse Q36);
  - companion passages (D-090 condition passages, `exempt`), sent whole.
Safety valve: if pruning would remove more than PRUNE_MAX_CUT of the context tokens, nothing is pruned.

Pruning never changes doc_id, page or section; a pruned passage keeps its full text in "text_full" (the citation
snippet shown to the user comes from it) and the indices of its kept sentences in "kept_sentences".
"""
from __future__ import annotations

import os
import re
import time
from typing import Callable

import numpy as np

MODES = ("off", "embed")
GAP = " … "

# --- sentence splitting -----------------------------------------------------------------------------------------
# Split on ". " / "; " / line breaks, but not after abbreviations, numbers or clause labels. A wrong merge only keeps
# a little more text; a wrong split could cut a condition off its rule, so the rules lean towards merging.
ABBREVIATIONS = frozenset("""
    sec secs no nos e.g i.e viz cl cls r rr s ss art arts sch subs ins govt rs f ff ibid etc vol pp p para paras ch
    pt fig dr mr mrs ms st co ltd pvt inc vs v sr jr cf al approx min max dept regd reg regn reprod amdt amend
    cap clause notifn notfn ord sq w.e.f w.r.t u/s ml mg kg gm g km cm mm hon'ble
""".split())
RE_BREAK = re.compile(r"(?<=[.;])\s+|\s*\n+\s*")
RE_NUMBER = re.compile(r"^[(\[]?\d+[A-Za-z]?(\.\d+[A-Za-z]?)*[.)\]]?$")          # 3. 14.21. 10A. (2) [12.
RE_ROMAN = re.compile(r"^[(\[]?[ivxlcdm]+[.)\]]?$", re.IGNORECASE)                # iv. (ii) XII.
RE_CLAUSE = re.compile(r"^[(\[][A-Za-z0-9]{1,5}[)\]]\.?$")                       # (a) (a). (3A)
RE_DOTTED = re.compile(r"^([a-z]{1,3}\.)+[a-z]{1,3}$")
MIN_WORDS = 3                                                                     # shorter pieces are merged


def _no_split_after(piece: str) -> bool:
    """True when the text before a ". " break ends in something that is not a sentence end."""
    words = piece.rstrip(".").split()
    if not words:
        return True
    last = words[-1]
    word = last.lower().strip("([\"'")
    label = len(words) == 1 and (RE_NUMBER.match(last + ".") or RE_ROMAN.match(last + ".") or RE_CLAUSE.match(last))
    return (len(word) <= 1 or word in ABBREVIATIONS or bool(label) or bool(RE_CLAUSE.match(last))
            or bool(RE_DOTTED.match(word))                                      # e.g. i.e. w.e.f. S.O.
            or (bool(RE_NUMBER.match(last + ".")) and "." in last))       # "14.21." is a label, "2002." an end


def split_sentences(text: str) -> list[str]:
    """Sentences of a passage, in order; "".join-ing them with spaces gives the text back (whitespace aside)."""
    text = (text or "").strip()
    if not text:
        return []
    pieces, start = [], 0
    for m in RE_BREAK.finditer(text):
        piece, after = text[start:m.start()], text[m.end():m.end() + 1]
        if not piece.strip():
            continue
        if "\n" not in m.group() and piece.endswith(".") and (_no_split_after(piece) or after.islower()):
            continue                                       # not a sentence end: keep reading
        pieces.append(piece.strip())
        start = m.end()
    pieces.append(text[start:].strip())
    out: list[str] = []
    for p in (p for p in pieces if p):
        if out and len(out[-1].split()) < MIN_WORDS:        # a lone "(a)" or "Ibid." joins the next piece
            out[-1] = f"{out[-1]} {p}"
        else:
            out.append(p)
    if len(out) > 1 and len(out[-1].split()) < MIN_WORDS:
        out[-2:] = [f"{out[-2]} {out[-1]}"]
    return out


# --- protection rules -------------------------------------------------------------------------------------------
RE_PROVISO = re.compile(r"\b(provided\s+(that|further|also)|subject\s+to|except(ion|ions|ing)?\b|unless|"
                        r"notwithstanding|explanation)", re.IGNORECASE)
RE_HEADING = re.compile(r"^[\[(]?(\d+[A-Z]{0,2}\.|(rule|section|article|regulation|chapter|schedule|form|part|"
                        r"paragraph|clause|annex(ure)?|appendix)\s+[\dIVXLA-Z])", re.IGNORECASE)
RULES = ("best", "heading", "number", "proviso", "list")
RE_ITEM = re.compile(r"^[(\[](?:[a-z]{1,2}|[ivxlc]{1,6}|\d{1,3}[A-Za-z]?)[)\]]\s")
RE_QNUM = re.compile(r"\d+[A-Za-z]{0,2}(?:\(\w{1,5}\))*")


def is_proviso(sentence: str) -> bool:
    return bool(RE_PROVISO.search(sentence))


def is_item(sentence: str) -> bool:
    """A list item: "(b) they are ...", "(iv) the fee ...", "(2) Where ..."."""
    return bool(RE_ITEM.match(sentence.strip()))


def continues(previous: str, sentence: str) -> bool:
    """The rest of a clause cut at "; ": "(e) the data are sufficient;" + "in particular the product ..."."""
    return previous.rstrip().endswith(";") and sentence[:1].islower()


def is_heading(sentence: str) -> bool:
    return bool(RE_HEADING.match(sentence.strip()))


def question_numbers(question: str) -> list[str]:
    """Numbers and provision references in the question: "Section 3(p)" -> ["3(p)"]; "Rule 158B" -> ["158B"]."""
    return list(dict.fromkeys(RE_QNUM.findall(question or "")))


def has_number(sentence: str, numbers: list[str]) -> bool:
    return any(re.search(rf"(?<![\w(]){re.escape(n)}(?![\w(])", sentence) for n in numbers)


# --- settings ---------------------------------------------------------------------------------------------------
def settings() -> dict:
    mode = (os.getenv("PRUNE_MODE") or "off").strip().lower()
    if mode not in MODES:
        raise ValueError(f"PRUNE_MODE must be one of {MODES}, got {mode!r}")
    return {"mode": mode, "threshold": float(os.getenv("PRUNE_EMBED_THRESHOLD") or 0.7),
            "max_cut": float(os.getenv("PRUNE_MAX_CUT") or 0.9)}


def _default_encoder():
    """The bge model retrieval already loaded, and its query prefix."""
    from src.retrieval.embed import QUERY_PREFIX, model_name
    from src.retrieval.search import get_retriever
    retriever = get_retriever("embedding")
    info = getattr(retriever, "info", None) or getattr(retriever, "meta", None) or {}
    return retriever.model, info.get("query_prefix", QUERY_PREFIX.get(model_name(), ""))


def count_tokens(encoder, text: str) -> int:
    """Context size in the encoder's own tokens (an estimate of Gemini tokens, used the same way for all modes)."""
    tok = getattr(encoder, "tokenizer", None)
    if tok is not None:
        return len(tok(text, add_special_tokens=False)["input_ids"])
    return len(text.split())


# --- pruning ----------------------------------------------------------------------------------------------------
def score_sentences(question: str, sentences: list[str], encoder, query_prefix: str = "") -> np.ndarray:
    """Cosine similarity of each sentence to the question (one encoder call)."""
    if not sentences:
        return np.zeros(0)
    vecs = encoder.encode([query_prefix + question] + sentences, normalize_embeddings=True, convert_to_numpy=True)
    vecs = np.asarray(vecs, dtype=float)
    return vecs[1:] @ vecs[0]


def keep_indices(sentences: list[str], scores, threshold: float, numbers: list[str]) -> tuple[list[int], dict]:
    """Which sentences of one passage to keep, and how often each protection rule added one."""
    keep = {i for i, s in enumerate(scores) if s >= threshold}
    fired = dict.fromkeys(RULES, 0)

    def add(i: int, rule: str) -> None:
        if i not in keep:
            keep.add(i)
            fired[rule] += 1
    add(int(np.argmax(scores)), "best")
    if is_heading(sentences[0]):
        add(0, "heading")
    for i, s in enumerate(sentences):
        if numbers and has_number(s, numbers):
            add(i, "number")
        if is_proviso(s):
            add(i, "proviso")
    for i, s in enumerate(sentences):                   # the items of a kept list stay with it, in a run,
        if i - 1 in keep and (is_item(s) or continues(sentences[i - 1], s)):   # with the rest of each clause
            add(i, "list")
    return sorted(keep), fired


def join_kept(sentences: list[str], kept: list[int]) -> str:
    """Kept sentences in their order; " … " marks where sentences were left out."""
    out, prev = [], -1
    for i in kept:
        if i != prev + 1:
            out.append(GAP.strip())
        out.append(sentences[i])
        prev = i
    if kept and kept[-1] < len(sentences) - 1:
        out.append(GAP.strip())
    return " ".join(out)


def prune(question: str, passages: list[dict], threshold: float = 0.7, max_cut: float = 0.9,
          exempt: set | None = None, encoder=None, query_prefix: str | None = None,
          tokens: Callable[[str], int] | None = None) -> tuple[list[dict], dict]:
    """(passages to send, stats). Passages whose chunk_id is in `exempt` are sent whole; every passage is sent
    (its best sentence at least), and doc_id/page/section are never changed."""
    t0 = time.perf_counter()
    if encoder is None:
        encoder, prefix = _default_encoder()
        query_prefix = prefix if query_prefix is None else query_prefix
    count = tokens or (lambda t: count_tokens(encoder, t))
    exempt = exempt or set()
    numbers = question_numbers(question)
    split = [split_sentences(r["text"]) for r in passages]
    todo = [i for i, r in enumerate(passages) if r.get("chunk_id") not in exempt and len(split[i]) > 1]
    flat = [s for i in todo for s in split[i]]
    scores = score_sentences(question, flat, encoder, query_prefix or "")
    out, fired, at = list(passages), dict.fromkeys(RULES, 0), 0
    n_sent = sum(len(x) for x in split)
    n_kept = n_sent
    for i in todo:
        sentences = split[i]
        kept, why = keep_indices(sentences, scores[at:at + len(sentences)], threshold, numbers)
        at += len(sentences)
        for rule, n in why.items():
            fired[rule] += n
        n_kept -= len(sentences) - len(kept)
        out[i] = {**passages[i], "text": join_kept(sentences, kept), "text_full": passages[i]["text"],
                  "kept_sentences": kept, "n_sentences": len(sentences), "sentences": sentences}
    before = sum(count(r["text"]) for r in passages)
    after = sum(count(r["text"]) for r in out)
    cut = 1 - after / before if before else 0.0
    valve = cut > max_cut
    if valve:                                            # suspiciously aggressive: send everything instead
        out, after, cut, n_kept = list(passages), before, 0.0, n_sent
    stats = {"mode": "embed", "threshold": threshold, "tokens_before": before, "tokens_after": after,
             "cut": round(cut, 4), "sentences": n_sent, "kept": n_kept, "valve": valve, "fired": fired,
             "ms": round(1000 * (time.perf_counter() - t0))}
    return out, stats


def full_text(passages: list[dict]) -> list[dict]:
    """The same passages with their original text (for citation snippets)."""
    return [{k: v for k, v in r.items() if k not in ("text_full", "kept_sentences", "n_sentences", "sentences")}
            | {"text": r.get("text_full", r["text"])} for r in passages]


def with_sentences(citations: list[dict], passages: list[dict]) -> list[dict]:
    """Add `sentences` [{text, sent}] to each citation whose passage was pruned (the source panel greys out the
    sentences that were not sent). The passage is the best-ranked one of that page, as in citation_objects."""
    best: dict[tuple[str, int], dict] = {}
    for r in passages:
        best.setdefault((r["doc_id"], r["page"]), r)
    out = []
    for c in citations:
        r = best.get((c["doc_id"], c["page"]))
        if r is not None and "kept_sentences" in r and len(r["kept_sentences"]) < r["n_sentences"]:
            kept = set(r["kept_sentences"])
            c = {**c, "sentences": [{"text": s, "sent": i in kept} for i, s in enumerate(r["sentences"])]}
        out.append(c)
    return out
