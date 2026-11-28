"""Day 12: citation post-check (SRS FR-G5) and citation objects for the API (SRS section 6).

- parse_citations: find [DOC_ID p.N] and the variants models produce ([DOC_ID p. N], [DOC_ID, p.N],
  [DOC_ID pp.N-M], [DOC_ID p.168, 170], [DOC_ID p.168; OTHER-ID p.3]) -> list of (doc_id, page) in order.
- normalise_citations: rewrite every bracket into canonical "[DOC_ID p.N]" brackets, one page each.
- check: split cited pages into valid (retrieved) and invalid (not retrieved = fabricated or wrong page).
- strip_invalid: remove invalid brackets from the text.
- strip_sources_block: drop a trailing "Sources and dates" block (used on refusals).
- citation_objects: one object per cited page (best-ranked retrieved chunk of that page), in order of first use.
"""
from __future__ import annotations

import re

SNIPPET_CHARS = 300
_DOC = r"[A-Z]{2,6}-\d{3}"
# A bracket that starts with a doc id: [AYUSH-002 p.168, 170] / [BD-001, p. 9] / [IP-001 pp.23-24; IP-003 p.3]
RE_BRACKET = re.compile(rf"\[\s*({_DOC}[^\]]*)\]")
RE_PART = re.compile(rf"({_DOC})\s*,?\s*(?:pp?\.?|pages?)\s*([\d\s,–\-and]+)", re.IGNORECASE)
RE_REPEAT = re.compile(rf"(\[{_DOC} p\.\d+\])(?:\s*\1)+")
RE_SOURCES = re.compile(r"\n\s*\**\s*Sources and dates\s*:?.*\Z", re.IGNORECASE | re.DOTALL)


def _pages(spec: str) -> list[int]:
    """'168, 170' -> [168, 170]; '23-24' / '23–24' -> [23, 24]; '5 and 6' -> [5, 6] (ranges capped at 10 pages)."""
    out: list[int] = []
    for part in re.split(r",|\band\b", spec):
        part = part.strip()
        if not part:
            continue
        m = re.fullmatch(r"(\d+)\s*[-–]\s*(\d+)", part)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            if a <= b <= a + 10:
                out.extend(range(a, b + 1))
            continue
        if part.isdigit():
            out.append(int(part))
    return out


def _bracket_pages(inner: str) -> list[tuple[str, int]]:
    pairs = []
    for m in RE_PART.finditer(inner):
        doc = m.group(1).upper()
        pairs.extend((doc, p) for p in _pages(m.group(2)))
    return pairs


def parse_citations(text: str) -> list[tuple[str, int]]:
    """Cited (doc_id, page) pairs in order of first appearance, without duplicates."""
    seen, out = set(), []
    for m in RE_BRACKET.finditer(text or ""):
        for pair in _bracket_pages(m.group(1)):
            if pair not in seen:
                seen.add(pair)
                out.append(pair)
    return out


def normalise_citations(text: str) -> str:
    """Rewrite each citation bracket into canonical one-page brackets: '[A p.1, 2]' -> '[A p.1] [A p.2]'.
    The same citation repeated back to back is written once."""
    def repl(m: re.Match) -> str:
        pairs = _bracket_pages(m.group(1))
        return " ".join(f"[{d} p.{p}]" for d, p in pairs) if pairs else m.group(0)
    return RE_REPEAT.sub(r"\1", RE_BRACKET.sub(repl, text or ""))


def check(text: str, retrieved: list[dict]) -> tuple[list[tuple[str, int]], list[tuple[str, int]]]:
    """(valid, invalid) cited pages; valid = the page was among the retrieved passages."""
    allowed = {(r["doc_id"], r["page"]) for r in retrieved}
    cited = parse_citations(text)
    return [c for c in cited if c in allowed], [c for c in cited if c not in allowed]


def strip_invalid(text: str, invalid: list[tuple[str, int]]) -> str:
    """Remove canonical brackets of invalid citations (call normalise_citations first)."""
    for d, p in invalid:
        text = re.sub(rf"\s?\[{re.escape(d)} p\.{p}\]", "", text)
    return text


def strip_sources_block(text: str) -> str:
    return RE_SOURCES.sub("", text or "").rstrip()


def citation_objects(cited: list[tuple[str, int]], retrieved: list[dict]) -> list[dict]:
    """One object per cited page, using the best-ranked retrieved chunk of that page (SRS section 6 fields)."""
    best: dict[tuple[str, int], dict] = {}
    for r in retrieved:                                  # retrieved is in rank order
        best.setdefault((r["doc_id"], r["page"]), r)
    out = []
    for key in cited:
        r = best.get(key)
        if r is None:
            continue
        out.append({"doc_id": r["doc_id"], "title": r.get("title", ""), "authority": r.get("authority", ""),
                    "jurisdiction": r.get("jurisdiction", ""), "date": r.get("date", ""), "page": r["page"],
                    "section": r.get("section", ""), "snippet": r["text"][:SNIPPET_CHARS],
                    "url": r.get("url", ""), "score": r.get("score")})
    return out
