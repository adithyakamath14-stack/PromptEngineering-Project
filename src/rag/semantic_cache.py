"""Phase 2: semantic answer cache (docs/PHASE2_PRUNING_LOG.md section 5.4), on with SEMCACHE=true.

A repeated or reworded question gets an earlier checked answer, with no LLM call. A stored answer is reused only
when ALL of these hold:
  - the two questions' bge embeddings have cosine similarity >= threshold;
  - they name the same legal references ("Section 3(p)", "Rule 158B", "Article 17", "Schedule T", "Form 24D",
    bare "3(p)", and ordinals: "First Schedule", "second proviso", "(Second Amendment) Rules") - an embedding
    model sees "Section 3(p)" and "Section 3(j)" as nearly the same text;
  - they contain the same numbers ("10 years" vs "20 years");
  - every other request field is identical (jurisdiction, category, language, mode, top_k, product);
  - the index has not changed since the answer was stored (chunks.jsonl size and time).
Questions in Devanagari are never matched by meaning (the embedding model is English-only); the exact-match
cache in the API still serves them.

Privacy: the question text is not kept, only its embedding, its legal references and its numbers.

    from src.rag.semantic_cache import SemanticCache
    cache = SemanticCache(encode, threshold=0.92, max_entries=500)
    hit = cache.lookup(question, context)          # None, or Hit(value, similarity)
    cache.store(question, context, response)       # only answers that passed the citation check
"""
from __future__ import annotations

import json
import re
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from threading import Lock

import numpy as np

from src.retrieval.corpus import CHUNKS

DEVANAGARI = re.compile(r"[\u0900-\u097F]")
# Kinds of provision a user may name, with the spellings that mean the same kind.
ABBREVIATIONS = {"s": "section", "ss": "section", "r": "rule"}     # only with a dot: "s.3(p)", "r.158B"
KINDS = {"section": "section", "sections": "section", "sec": "section",
         "sub-section": "subsection", "subsection": "subsection",
         "rule": "rule", "rules": "rule",
         "regulation": "regulation", "regulations": "regulation", "reg": "regulation",
         "article": "article", "articles": "article", "art": "article",
         "para": "paragraph", "paragraph": "paragraph", "schedule": "schedule", "form": "form",
         "chapter": "chapter", "clause": "clause", "part": "part", "annex": "annex", "annexure": "annex",
         "appendix": "appendix", "item": "item"}
_ID = (r"(?:\d+[A-Za-z]{0,4}(?:-[A-Za-z]{1,3})?"        # 3, 158B, 24D, 33-I, 33EEB
       r"|[IVXLC]{1,6}(?![A-Za-z])|[ivx]{1,4}(?![A-Za-z])"  # roman: IV, ii
       r"|[A-Z]{1,2}\d*(?![A-Za-z]))"                    # T, A, Y, M1
       r"(?:\s*\(\s*[0-9A-Za-z]{1,5}\s*\))*")            # (p), (4)(d)(ii)
RE_REF = re.compile(r"(?i:\b(?:(" + "|".join(ABBREVIATIONS) + r")\.|("
                    + "|".join(sorted(map(re.escape, KINDS), key=len, reverse=True)) + r")\b\.?))"
                    r"\s*(" + _ID + r")")
RE_BARE = re.compile(r"\b(\d+[A-Za-z]?(?:\s*\(\s*[0-9A-Za-z]{1,5}\s*\))+)")   # "3(p)", "10(4)(d)"
# Ordinal before the kind, with no digit to catch: "First Schedule", "second proviso", "(Fifth Amendment) Rules".
# "First" and "1st" give the same id; "Schedule I" stays "i", so the two forms never share an answer (a safe miss).
ORDINALS = {w: str(i) for i, w in enumerate(
    "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth".split(), start=1)}
ORDINAL_KINDS = {"schedule": "schedule", "schedules": "schedule", "chapter": "chapter", "part": "part",
                 "proviso": "proviso", "explanation": "explanation", "appendix": "appendix", "annex": "annex",
                 "annexure": "annex", "amendment": "amendment"}
RE_ORDINAL = re.compile(r"(?i)\b(" + "|".join(ORDINALS) + r"|\d{1,2}(?:st|nd|rd|th))\s+("
                        + "|".join(sorted(ORDINAL_KINDS, key=len, reverse=True)) + r")\b")
RE_NUMBER = re.compile(r"\d+(?:\.\d+)?")


def _norm_id(s: str) -> str:
    return re.sub(r"\s+", "", s).lower()


def legal_refs(text: str) -> frozenset[tuple[str, str]]:
    """The provisions a question names, as (kind, id): "sec. 3 (p)" -> ("section", "3(p)")."""
    text = text or ""
    refs = {(ABBREVIATIONS[m.group(1).lower()] if m.group(1) else KINDS[m.group(2).lower()], _norm_id(m.group(3)))
            for m in RE_REF.finditer(text)}
    rest = RE_REF.sub(" ", text)                       # a bare "3(p)" not already part of "Section 3(p)"
    refs |= {("ref", _norm_id(m.group(1))) for m in RE_BARE.finditer(rest)}
    refs |= {(ORDINAL_KINDS[m.group(2).lower()], ORDINALS.get(m.group(1).lower()) or m.group(1)[:-2])
             for m in RE_ORDINAL.finditer(text)}
    return frozenset(refs)


def numbers(text: str) -> frozenset[str]:
    """Every number in the question, so "10 years" and "20 years" never share an answer."""
    return frozenset(n.lstrip("0") or "0" for n in RE_NUMBER.findall(text or ""))


def index_version() -> str:
    """Changes whenever chunks.jsonl is rebuilt (the vector store refuses to load a stale index the same way)."""
    try:
        st = CHUNKS.stat()
        return f"{st.st_size}:{st.st_mtime_ns}"
    except OSError:
        return "missing"


def context_key(context: dict) -> str:
    """Every request field except the question must match exactly."""
    return json.dumps(context, sort_keys=True, default=str)


@dataclass
class Hit:
    value: dict
    similarity: float


@dataclass
class _Entry:
    vector: np.ndarray
    refs: frozenset
    nums: frozenset
    context: str
    value: dict


class SemanticCache:
    """In-memory, thread-safe, size-limited (least recently used is dropped first)."""

    def __init__(self, encode: Callable[[list[str]], np.ndarray], threshold: float = 0.92,
                 max_entries: int = 500, version: Callable[[], str] = index_version):
        self.encode, self.threshold, self.max_entries, self.version = encode, threshold, max_entries, version
        self._d: OrderedDict[int, _Entry] = OrderedDict()
        self._lock, self._next, self._version = Lock(), 0, None
        self.hits = self.misses = 0

    def __len__(self) -> int:
        return len(self._d)

    @staticmethod
    def eligible(question: str) -> bool:
        return bool((question or "").strip()) and not DEVANAGARI.search(question)

    def _vector(self, question: str) -> np.ndarray:
        v = np.asarray(self.encode([question.strip()])[0], dtype=np.float32)
        n = float(np.linalg.norm(v))
        return v / n if n else v

    def _check_version(self) -> None:
        """Called with the lock held: a rebuilt index makes every stored answer suspect."""
        v = self.version()
        if v != self._version:
            self._d.clear()
            self._version = v

    def clear(self) -> None:
        with self._lock:
            self._d.clear()

    def lookup(self, question: str, context: dict) -> Hit | None:
        if self.max_entries <= 0 or not self.eligible(question):
            return None
        refs, nums, ctx = legal_refs(question), numbers(question), context_key(context)
        with self._lock:
            self._check_version()
            ids = [i for i, e in self._d.items() if e.context == ctx and e.refs == refs and e.nums == nums]
        if not ids:
            self.misses += 1
            return None
        q = self._vector(question)                     # encode outside the lock (tens of milliseconds)
        with self._lock:
            ids = [i for i in ids if i in self._d]
            if not ids:
                self.misses += 1
                return None
            sims = np.stack([self._d[i].vector for i in ids]) @ q
            best = int(np.argmax(sims))
            if float(sims[best]) < self.threshold:
                self.misses += 1
                return None
            self._d.move_to_end(ids[best])
            self.hits += 1
            return Hit(self._d[ids[best]].value, round(float(sims[best]), 4))

    def store(self, question: str, context: dict, value: dict) -> bool:
        """Keep an answer. The caller stores only answers that passed the citation post-check (never 503s)."""
        if self.max_entries <= 0 or not self.eligible(question):
            return False
        entry = _Entry(self._vector(question), legal_refs(question), numbers(question), context_key(context),
                       value)
        with self._lock:
            self._check_version()
            self._d[self._next] = entry
            self._next += 1
            while len(self._d) > self.max_entries:
                self._d.popitem(last=False)
        return True


def bge_encoder() -> Callable[[list[str]], np.ndarray]:
    """The embedding model the retriever already loaded; questions are compared without the query prefix
    (bge's prefix is for question-to-passage search, not question-to-question)."""
    from src.retrieval.search import get_retriever
    model = get_retriever("embedding").model
    return lambda texts: model.encode(texts, normalize_embeddings=True, convert_to_numpy=True)
