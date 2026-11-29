"""Day 4: clean one page of extracted text (SRS FR-I3).

Used by chunk.py; works line by line so headings stay on their own line for section detection.

Removes:
- Hindi lines: Unicode Devanagari, and Hindi typed in a legacy (non-Unicode) font that PyMuPDF
  returns as Latin letters (e.g. "Hkkjr dk jkti=k" in IP-005 headers). Whole pages are NOT
  dropped, because some gazette pages mix Hindi and English (PROJECT_LOG D-013).
- Repeated page furniture found in the Day 4 survey: India Code watermark, CDSCO footer
  "... Page N of 963", gazette headers "THE GAZETTE OF INDIA : EXTRAORDINARY" / "[PART II—SEC. 3(i)]",
  IP India "<<previous / next>>" and "THE PATENTS RULES, 2003" running header, "Page N of M",
  "GRATK/DC/7", and lines that are only a page number.
- Amendment footnote markers glued to text ("729[158B." -> "[158B.").
Fixes words hyphenated across lines and normalises whitespace.

Debug a page:  python -m src.ingestion.clean BD-004 3
"""
from __future__ import annotations

import json
import re
import sys

DEVANAGARI_LINE_RATIO = 0.30

# Frequent words of Hindi typed in the Kruti Dev legacy font (as PyMuPDF returns them).
LEGACY_HINDI_TOKENS = {
    "dk", "ds", "esa", "gS", "dh", "vkSj", "fd", "ls", "dks", "ij", "fy,", ";k", "bl", "mDr",
    "vf/kfu;e", "fu;e", "ljdkj", "Hkkjr", "gksxk", "fd;k", "tk,xk", "djus", "jkti=k", "vlk/kj.k",
}
# Kruti Dev spellings seen in IP-005 mastheads/headers ("Hkkx", "vlk/kj.k", "ubZ fnYyh", ...) and
# characters that never occur in the English corpus text.
LEGACY_HINDI_MARKERS = re.compile(r"hkkx|hkkjr|vlk/kj|izkf/|ubz fnyyh|jftlv|\[k\.m|[¹ºªö]", re.IGNORECASE)

BOILERPLATE = [re.compile(p, re.IGNORECASE) for p in (
    r"indiacode",
    r"\d{1,4}",                                                    # bare page number
    r"central drugs standard control organization,.*page \d+ of \d+",
    r"the gazette of india\s*:\s*extraordinary",
    r"\[\s*part\s+[ivx]+\s*[—–-]\s*sec\.?\s*\d*\s*(\([ivx]+\))?\s*\]",
    r"<<\s*previous",
    r"next\s*>>",
    r"page \d+( of \d+)?",
    r"gratk/dc/\d+",
    r"the patents rules,? 2003",
    # Gazette of India masthead on the first page of each notification
    r"\d+ gi/\d{4}",
    r"\(\d\)",
    r"regd\.? no\.? d\.? ?l\.?-\d+/\d+",
    r"x+gid[a-z]+x+",
    r"extraordinary",
    r"published by authority",
    r"part [ivx]+\s*[—–-]\s*section \d+(\s*[—–-]\s*sub-section \(\w+\))?",
)]

FOOTNOTE_MARKER = re.compile(r"(?<![\w\]])\d{1,4}(?=\[)")         # "729[158B." -> "[158B."
HYPHEN_END = re.compile(r"[A-Za-z]-$")
# "Article" and its number on two lines (CBD booklets): join them before bare numbers are dropped.
SPLIT_ARTICLE = re.compile(r"(?m)^[ \t]*Article[ \t]*\n\s*(\d{1,2})[ \t]*$")


def _is_indic(c: str) -> bool:
    # Devanagari, Vedic Extensions (PyMuPDF emits these for some gazette fonts), Devanagari Extended
    return "ऀ" <= c <= "ॿ" or "᳐" <= c <= "᳿" or "꣠" <= c <= "ꣿ"


def devanagari_ratio(text: str) -> float:
    chars = [c for c in text if c.isalpha() or _is_indic(c)]
    if not chars:
        return 0.0
    return sum(_is_indic(c) for c in chars) / len(chars)


def is_hindi(line: str) -> bool:
    if devanagari_ratio(line) > DEVANAGARI_LINE_RATIO:
        return True
    if LEGACY_HINDI_MARKERS.search(line):
        return True
    toks = line.split()
    return len(toks) >= 2 and sum(t in LEGACY_HINDI_TOKENS for t in toks) >= 2


def is_boilerplate(line: str) -> bool:
    return any(p.fullmatch(line) for p in BOILERPLATE)


def clean_lines(text: str) -> list[str]:
    """Return the cleaned, non-empty lines of one page, in reading order."""
    out: list[str] = []
    for raw in SPLIT_ARTICLE.sub(r"Article \1", text).splitlines():
        line = re.sub(r"\s+", " ", raw).strip()
        if not line or is_hindi(line) or is_boilerplate(line):
            continue
        line = FOOTNOTE_MARKER.sub("", line)
        # De-hyphenate: "manufac-" + "ture ..." -> "manufacture ..."
        if out and HYPHEN_END.search(out[-1]) and line[:1].islower():
            first, _, rest = line.partition(" ")
            out[-1] = out[-1][:-1] + first
            if rest:
                out.append(rest)
            continue
        out.append(line)
    return out


def clean_text(text: str) -> str:
    return " ".join(clean_lines(text))


def _debug(doc_id: str, page: int) -> int:
    from src.ingestion.extract import OUT
    with OUT.open(encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            if rec["doc_id"] == doc_id and rec["page"] == page:
                lines = clean_lines(rec["text"])
                print(f"--- {doc_id} p.{page}: {len(rec['text'].split())} words raw -> "
                      f"{sum(len(x.split()) for x in lines)} words clean ---")
                print("\n".join(lines))
                return 0
    print(f"{doc_id} p.{page} not found in pages.jsonl", file=sys.stderr)
    return 1


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    if len(sys.argv) != 3 or not sys.argv[2].isdigit():
        sys.exit("usage: python -m src.ingestion.clean <DOC_ID> <PAGE>")
    sys.exit(_debug(sys.argv[1], int(sys.argv[2])))
