"""Day 4: pages.jsonl -> cleaned, sectioned chunks -> data/processed/chunks.jsonl (SRS FR-I4, FR-I5).

One JSON object per chunk (SRS section 7):
    {"chunk_id": "BD-003_p17_c2", "doc_id": "BD-003", "page": 17, "section": "Regulation 13",
     "text": "...", "n_words": 212}

Rules:
- A chunk never crosses a page (so every chunk has exactly one citable page) and therefore never
  crosses a document.
- Target ~200 words (150-250), ~30-word overlap between neighbouring chunks of the same page.
  A cut prefers a section heading (no overlap needed there), then a sentence end.
- `section` = the heading in force at the start of the chunk, carried across pages, followed by the headings
  that start inside it ("Section 21; Section 22", at most MAX_LABELS) ("" when none was detected).
  Label prefix comes from the registry doc_type:
  act -> "Section 6", rules -> "Rule 158B", regulation -> "Regulation 13", treaty -> "Article 3",
  guideline -> "Para 3.1", notification -> bare number (they mix amendment paragraphs and new rules).
- Pages with no text layer are skipped; chunks under MIN_CHUNK_WORDS are dropped.

Usage (from the project root):
    python -m src.ingestion.chunk                # build chunks.jsonl and print the per-doc table
    python -m src.ingestion.chunk --sample 20    # print 20 random chunks for the human quality read
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
from collections import defaultdict

from src.ingestion.clean import clean_lines
from src.ingestion.extract import OUT as PAGES
from src.ingestion.registry import ROOT, load_registry

OUT = ROOT / "data" / "processed" / "chunks.jsonl"
SHORT_PAGES: list[str] = []   # pages skipped because they have under MIN_REAL_WORDS real words

TARGET_WORDS = 200
MAX_WORDS = 250
MIN_SPLIT_WORDS = 100     # do not cut at a heading if the chunk would be shorter than this
OVERLAP_WORDS = 30
MIN_TAIL_WORDS = 80       # a leftover shorter than this is merged into the previous chunk
MIN_CHUNK_WORDS = 20      # shorter last pieces are merged into the previous chunk of the page
MIN_REAL_WORDS = 8        # text with fewer real words (3+ letters, not Roman numerals) is skipped
MAX_LABELS = 4            # headings named in one chunk's `section`
NOT_A_PROVISION = {"Contents", "Amendment footnotes"}
# Some justified headings are extracted one word per line ("[27." / "Penalty" / "for" / ...).
SPLIT_HEADING_LINES = 40
# A split heading must end like an Act heading, ".—" or ".–": numbered table rows also come one word per line.
RE_SPLIT_HEADING = re.compile(r"\[?\d{1,3}[A-Z]{0,4}\.\s+\[?[A-Z“\"][^—–]{1,180}?\.\s*[—–]")
RE_WORD = re.compile(r"\b(?![ivxlcdm]+\b|[IVXLCDM]+\b)[A-Za-z]{3,}")

PREFIX = {"act": "Section", "rules": "Rule", "regulation": "Regulation", "treaty": "Article",
          "directive": "Article", "guideline": "Para", "notification": "", "schedule": ""}
# Treaties and EU directives head their provisions "Article 5" or "Article 9bis".
ARTICLE_TYPES = {"treaty", "directive"}
RE_ARTICLE_MIXED = re.compile(r"(?:ARTICLE|Article)\s+(\d+(?:bis|ter|quater|quinquies|sexies|[a-z])?)")
# An annex heading is a line of its own followed by a title in capitals or an initial capital.
RE_ANNEX = re.compile(r"ANNEX(?: TO THE TRIPS AGREEMENT)?|APPENDIX TO THE ANNEX.*|Annex(?: [IVX]+)?")
# First PDF page to index: earlier pages are covers, contents lists or a publisher's introduction.
INDEX_FROM = {"CBD-001": 6, "CBD-002": 4, "WIPO-003": 6, "WIPO-004": 3, "WIPO-005": 3, "WIPO-006": 2,
              "US-001": 5}
# Running headers and footers of single documents.
FURNITURE = {doc: re.compile(pattern, re.IGNORECASE) for doc, pattern in {
    "CBD-001": r"convention on biological diversity",
    "CBD-002": r"nagoya protocol on access and benefit-?\s*sharing",
    "WIPO-003": r"patent cooperation treaty",
    "WIPO-004": r"protocol",
    "WIPO-005": r"geneva act \(1999\)",
    "WIPO-006": r"page \d+ ?/ ?\d+",
    "EU-001": r"official journal of the european union|l ?136/\d+|en|30\.4\.2004",
    "US-001": r"contains nonbinding recommendations",
}.items()}

ORDINALS = "FIRST|SECOND|THIRD|FOURTH|FIFTH|SIXTH|SEVENTH|EIGHTH|NINTH|TENTH|ELEVENTH|TWELFTH"
RE_ARTICLE = re.compile(r"ARTICLE\s+(\d+[A-Z]?)")
RE_RULE_LINE = re.compile(r"Rule\s+(\d+[A-Z]{0,3})")                       # IP-002 page headings
# A schedule heading is a line on its own: "SCHEDULE A", "[SCHEDULE H1", "1252 [SCHEDULE P", "[SCHEDULE L-I",
# "[SCHEDULE U (I)", "THE FIRST SCHEDULE". Lines such as "SCHEDULE X TO THE DRUGS ..." are mentions, not headings.
RE_SCHEDULE = re.compile(rf"(?:\d+\s*)?\[?(?:THE\s+)?(?:({ORDINALS})\s+)?SCHEDULE"
                         r"(?:[\s-]+([A-Z]{1,2}\d?(?:-[IVX]+|-\d+)?(?:\s+[IVX]+)?(?:\s*\([IVX\d]+\))?|\d+))?\]?\.?")
# "-I" and "-O" are written with a hyphen so that they are not read as 1 and 0: "33-I", "33-O".
NUMBER = r"\d{1,3}(?:-[IO])?[A-Z]{0,4}"
RE_NUM_ONLY = re.compile(rf"\[?({NUMBER})\.")                               # "30." alone on a line
# "158B. Guidelines for issue of licence ... drugs.—"  /  "13. Procedure for access ... . –"
RE_LEGAL = re.compile(rf"\[?({NUMBER})\.\s+\[?([A-Z“\"][^—–\n]{{1,180}}?)\s*[.:,]?\s*(?:—|–|\.-|-(?=[\s(]|$))")
RE_TOC = re.compile(r"(ARRANGEMENT OF (SECTIONS|RULES|REGULATIONS|CLAUSES)|CONTENTS|TABLE OF CONTENTS)\.?",
                    re.IGNORECASE)
RE_GUIDE = re.compile(r"(\d{1,2}(?:\.\d{1,2})*)\.?\s+([A-Z][A-Za-z ,()&/'-]{3,80})")
# Amendment footnotes, e.g. "1205. Subs. by G.S.R. 431(E), dated 30th June, 2005, ..."
RE_FOOTNOTE = re.compile(r"\d{1,4}\.\s*(Subs|Ins|Omitted|Added|Renumbered|Re-numbered|The words|Clause|Sub-rule)\b")
RE_AMEND = re.compile(r"(\d{1,4}\.\s*)?(Subs|Ins|Omitted|Added|Renumbered|Re-numbered)\.?,?\s+(by|vide)\b")
RE_FN_NUM = re.compile(r"\d{1,4}\.")
# Documents whose rule headings have no dash ("21. Application for permission ..."): a plain "N. Title" line
# counts only if N follows the previous rule closely, so numbered lists are not mistaken for rules.
PLAIN_HEADING_DOCS = {"DRG-001"}
RE_PLAIN = re.compile(r"(\d{1,3}[A-Z]?)\. [A-Z].{3,}")
PLAIN_JUMP = 3
# Documents whose schedule headings are mixed case: "Schedule A" alone on a line, followed by "[See ...".
# The second condition rejects "Schedule A" wrapped inside a table cell.
MIXED_SCHEDULE_DOCS = {"FOOD-001"}
RE_MIXED_SCHEDULE = re.compile(r"Schedule ([A-Z])")
# The appendix printed after an Act explains the original Bill. It is not law (and can be outdated), so it
# is not indexed.
OBJECTS = "Statement of Objects and Reasons"
# Superseded provisions inside a document that is otherwise current (SRS CR-3): not indexed.
# AYUSH-002 Part XA and Schedule Y no longer apply to new drugs for human use: rule 122DAA inserted by
# rule 97 of the New Drugs and Clinical Trials Rules, 2019 (DRG-001 p.81).
# BD-002 rule 19 and the old Forms 11 and 12 (its page 80) were substituted by BD-004 from 1 November 2025.
SUPERSEDED_PAGES = {"BD-002": {80}}
SUPERSEDED = {"BD-002": {"Rule 19"},
              "AYUSH-002": {"Schedule Y", "Rule 122A", "Rule 122B", "Rule 122D", "Rule 122DA", "Rule 122DAB",
                            "Rule 122DAC", "Rule 122DC", "Rule 122DD", "Rule 122E"}}
MAX_JUMP = 30   # sections/rules move forward in small steps; bigger or backward jumps are false headings


def following(lines: list[str], i: int) -> str:
    """The text after line i that a heading starting there may continue into: the next line, or, when a bare
    section number is followed by single-word lines, enough of them to hold the heading."""
    after = lines[i + 1:i + 3]
    if len(after) == 2 and RE_NUM_ONLY.fullmatch(lines[i]) and all(len(x.split()) == 1 for x in after):
        joined = " ".join(lines[i + 1:i + 1 + SPLIT_HEADING_LINES])
        if RE_SPLIT_HEADING.match(f"{lines[i]} {joined}"):
            return joined
    return after[0] if after else ""


def section_label(first: str, inside: list[str], superseded: set[str]) -> str:
    """`first` plus the other provisions that start inside the chunk, in reading order, without repeats."""
    labels = [first] if first else []
    for label in inside:
        if label not in labels and label not in NOT_A_PROVISION and label != OBJECTS and label not in superseded:
            labels.append(label)
    return "; ".join(labels[:MAX_LABELS])


class SectionTracker:
    """Detects section headings line by line and remembers where we are in the document."""

    def __init__(self, doc_type: str, plain_headings: bool = False, mixed_schedules: bool = False):
        self.doc_type = doc_type
        self.plain_headings = plain_headings
        self.mixed_schedules = mixed_schedules
        self.prefix = PREFIX.get(doc_type, "")
        self.numbered = self.prefix in ("Section", "Rule", "Regulation")
        self.in_toc = self.in_schedule = self.in_notes = False
        self.num: int | None = None          # last accepted section/rule number
        self.rejected: int | None = None     # last rejected number (two in a row in order => resync)

    def start_page(self, lines: list[str]) -> int | None:
        """If this page is mostly amendment footnotes (the block at the end of AYUSH-002), return the
        index of the first footnote line (the caller then sets `in_notes`); else None.

        Footnotes look like "1205. Subs. by G.S.R. ..." or "1205." on one line and "Subs. by ..." on the next.
        """
        if self.in_notes or len(lines) < 5:
            return None
        amend = sum(bool(RE_AMEND.match(x)) for x in lines)
        marks = sum(bool(RE_FOOTNOTE.match(x) or RE_AMEND.match(x) or RE_FN_NUM.fullmatch(x)) for x in lines)
        if amend < 3 or marks < 0.4 * len(lines):
            return None
        for i, x in enumerate(lines):
            nxt = lines[i + 1] if i + 1 < len(lines) else ""
            if RE_FOOTNOTE.match(x) or RE_AMEND.match(x) or (RE_FN_NUM.fullmatch(x) and RE_AMEND.match(nxt)):
                return i
        return 0

    def feed(self, line: str, nxt: str) -> str | None:
        """Return a section label if `line` starts a section, else None."""
        if self.in_notes:
            return None
        if line == OBJECTS.upper():
            self.in_notes = True             # nothing after it is a provision
            return OBJECTS
        # A table of contents only comes before the first real provision (a "CONTENTS" line inside a
        # schedule, e.g. AYUSH-002 p.847, must not switch it back on).
        if self.num is None and not self.in_schedule and RE_TOC.fullmatch(line):
            self.in_toc = True
            return "Contents"
        if self.doc_type in ARTICLE_TYPES:
            return self._treaty(line, nxt)
        if m := RE_ARTICLE.fullmatch(line):
            self.in_toc = False
            return f"Article {m.group(1)}"
        if line.isupper() and len(line) < 60 and (m := RE_SCHEDULE.fullmatch(line)):
            if self.in_toc:                  # schedule names listed in a table of contents
                return None
            self.in_schedule = True
            ordinal, letter = m.group(1), m.group(2)
            if ordinal:
                return f"{ordinal.title()} Schedule"
            return f"Schedule {' '.join(letter.split())}" if letter else "Schedule"
        if self.mixed_schedules and nxt.startswith("[See") and (m := RE_MIXED_SCHEDULE.fullmatch(line)):
            self.in_schedule = True
            return f"Schedule {m.group(1)}"
        if self.in_schedule:                 # numbered paragraphs inside a schedule keep the schedule label
            return None
        label = self._number(line, nxt)
        if label is None:
            return self._plain(line)
        if self.numbered and not self._in_order(int(re.match(r"\d+", label).group())):
            return None
        self.in_toc = False
        return f"{self.prefix} {label}".strip()

    def _treaty(self, line: str, nxt: str) -> str | None:
        """Only article and annex headings count: numbered paragraphs are not provisions of their own."""
        if RE_ANNEX.fullmatch(line) and nxt[:1].isupper():
            self.in_schedule = True          # "Article 1" inside an annex belongs to the annex
            return "Annex" if line.startswith(("ANNEX", "APPENDIX")) else line
        if self.in_schedule:
            return None
        if m := RE_ARTICLE_MIXED.fullmatch(line):
            # No instrument here has 100 articles: a third digit is a footnote mark ("Article 10" + 2).
            number = m.group(1)
            return f"Article {number[:2] if number.isdigit() else number}"
        return None

    def _number(self, line: str, nxt: str) -> str | None:
        if m := RE_RULE_LINE.fullmatch(line):
            return m.group(1)
        if m := RE_LEGAL.match(line):
            return m.group(1)
        if (m := RE_NUM_ONLY.fullmatch(line)) and RE_LEGAL.match(f"{line} {nxt}"):
            return m.group(1)                # "30." on its own line, title on the next line
        if len(line) < 120 and (m := RE_LEGAL.match(f"{line} {nxt}")):
            return m.group(1)                # heading wrapped onto the next line
        if self.doc_type == "guideline" and (m := RE_GUIDE.fullmatch(line)):
            return m.group(1)
        return None

    def _plain(self, line: str) -> str | None:
        if not self.plain_headings or not (m := RE_PLAIN.fullmatch(line)):
            return None
        n = int(re.match(r"\d+", m.group(1)).group())
        if not 0 < n - (self.num or 0) <= PLAIN_JUMP:
            return None
        self.num, self.rejected, self.in_toc = n, None, False
        return f"{self.prefix} {m.group(1)}".strip()

    def _in_order(self, n: int) -> bool:
        ok = self.num is None or 0 <= n - self.num <= MAX_JUMP
        if not ok and self.rejected is not None and 0 < n - self.rejected <= MAX_JUMP:
            ok = True                        # two consistent headings in a row: we had lost track, resync
        if ok:
            self.num, self.rejected = n, None
        else:
            self.rejected = n
        return ok


def split_page(words: list[str], heads: dict[int, str]) -> list[tuple[int, int]]:
    """Return (start, end) word ranges for one page. Every word of the page is in some range."""
    n, spans, start = len(words), [], 0
    head_pos = sorted(heads)
    while start < n:
        remaining = n - start
        if remaining <= MAX_WORDS:
            spans.append((start, n))
            break
        cut = next((h for h in head_pos if start + MIN_SPLIT_WORDS <= h <= start + MAX_WORDS), None)
        if cut is not None:
            end, nxt = cut, cut                                   # clean cut at a heading, no overlap
        elif remaining < TARGET_WORDS + MIN_TAIL_WORDS:
            end = start + (remaining + OVERLAP_WORDS) // 2        # avoid a tiny tail: two equal halves
            nxt = end - OVERLAP_WORDS
        else:
            end = start + TARGET_WORDS
            for i in range(start + MAX_WORDS - 20, start + 150, -1):  # prefer a sentence end
                if words[i - 1].endswith((".", ";", ":")):
                    end = i
                    break
            nxt = end - OVERLAP_WORDS
        spans.append((start, end))
        start = nxt
    # A very short last piece (e.g. after a heading cut) joins the previous chunk instead of being lost.
    if len(spans) > 1 and spans[-1][1] - spans[-1][0] < MIN_CHUNK_WORDS:
        last = spans.pop()
        spans[-1] = (spans[-1][0], last[1])
    return spans


def chunk_document(doc_id: str, doc_type: str, pages: list[dict]) -> list[dict]:
    chunks, section = [], ""
    tracker = SectionTracker(doc_type, plain_headings=doc_id in PLAIN_HEADING_DOCS,
                             mixed_schedules=doc_id in MIXED_SCHEDULE_DOCS)
    for page in sorted(pages, key=lambda p: p["page"]):
        if not page["has_text_layer"] or page["page"] < INDEX_FROM.get(doc_id, 1):
            continue
        lines = clean_lines(page["text"])
        if furniture := FURNITURE.get(doc_id):
            lines = [x for x in lines if not furniture.fullmatch(x)]
        words: list[str] = []
        heads: dict[int, str] = {}
        notes_from = tracker.start_page(lines)
        for i, line in enumerate(lines):
            nxt = following(lines, i)
            if i == notes_from:
                tracker.in_notes = True                           # from here on: no more section headings
                heads[len(words)] = "Amendment footnotes"
            elif label := tracker.feed(line, nxt):
                heads[len(words)] = label
            words.extend(line.split())
        if not words:
            continue
        k = 0
        for start, end in split_page(words, heads):
            # section in force at the chunk start = last heading at or before `start`
            for pos in sorted(heads):
                if pos <= start:
                    section = heads[pos]
            sec = section or next((heads[p] for p in sorted(heads) if start < p < end), "")
            text = " ".join(words[start:end])
            inside = [heads[p] for p in sorted(heads) if start < p < end]
            # Skip text with almost no real words: leftovers of Hindi pages such as "(2) (3) (4)",
            # dotted form lines, fee-number tables. Short real pages (a one-rule IP-002 page) are kept.
            if len(RE_WORD.findall(text)) < MIN_REAL_WORDS:
                SHORT_PAGES.append(f"{doc_id} p.{page['page']}: {text[:60]}")
                continue
            k += 1
            chunks.append({"chunk_id": f"{doc_id}_p{page['page']}_c{k}", "doc_id": doc_id,
                           "page": page["page"], "section": sec,
                           "label": section_label(sec, inside, SUPERSEDED.get(doc_id, set())),
                           "text": text, "n_words": end - start})
        for pos in sorted(heads):                                 # carry the last heading to the next page
            section = heads[pos]
    return chunks


def load_pages() -> dict[str, list[dict]]:
    if not PAGES.exists():
        raise FileNotFoundError(f"{PAGES.relative_to(ROOT)} not found - run `python -m src.ingestion.extract`")
    by_doc: dict[str, list[dict]] = defaultdict(list)
    with PAGES.open(encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            by_doc[rec["doc_id"]].append(rec)
    return by_doc


def run_chunk() -> int:
    try:
        registry = {r["doc_id"]: r for r in load_registry(verified_only=True)}
        by_doc = load_pages()
    except FileNotFoundError as e:
        print(e, file=sys.stderr)
        return 1

    all_chunks, stats = [], []
    for doc_id, row in registry.items():
        if doc_id not in by_doc:
            print(f"  [WARN] {doc_id} is verified but has no pages - re-run extract", file=sys.stderr)
            continue
        chunks = chunk_document(doc_id, row.get("doc_type", ""), by_doc[doc_id])
        skip = SUPERSEDED.get(doc_id, set()) | {OBJECTS}
        old_pages = SUPERSEDED_PAGES.get(doc_id, set())
        dropped = [c for c in chunks if c["section"] in skip or c["page"] in old_pages]
        if dropped:
            chunks = [c for c in chunks if c["section"] not in skip and c["page"] not in old_pages]
            print(f"{doc_id}: {len(dropped)} chunks not indexed (superseded provisions or objects-and-reasons "
                  f"appendix; pages {min(c['page'] for c in dropped)}-{max(c['page'] for c in dropped)})")
        for c in chunks:                       # filtering used the main heading; store the full label
            c["section"] = c.pop("label")
        all_chunks.extend(chunks)
        sizes = [c["n_words"] for c in chunks] or [0]
        stats.append((doc_id, len({c["page"] for c in chunks}), len(chunks), min(sizes),
                      round(sum(sizes) / len(sizes)), max(sizes),
                      round(100 * sum(bool(c["section"]) for c in chunks) / max(len(chunks), 1))))
    for doc_id in set(by_doc) - set(registry):
        print(f"  [WARN] {doc_id} is in pages.jsonl but not verified - skipped", file=sys.stderr)

    # Sanity checks: unique ids, ids match their doc/page, sizes in range.
    ids = [c["chunk_id"] for c in all_chunks]
    assert len(ids) == len(set(ids)), "duplicate chunk_id"
    assert all(c["chunk_id"].startswith(f"{c['doc_id']}_p{c['page']}_") for c in all_chunks)

    tmp = OUT.with_suffix(".jsonl.tmp")
    with tmp.open("w", encoding="utf-8") as f:
        for c in all_chunks:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    tmp.replace(OUT)

    print(f"{'doc_id':<10}{'pages':>6}{'chunks':>7}{'min':>5}{'avg':>5}{'max':>5}{'%sect':>7}")
    for s in stats:
        print(f"{s[0]:<10}{s[1]:>6}{s[2]:>7}{s[3]:>5}{s[4]:>5}{s[5]:>5}{s[6]:>6}%")
    sizes = [c["n_words"] for c in all_chunks]
    print(f"{'TOTAL':<10}{sum(s[1] for s in stats):>6}{len(all_chunks):>7}{min(sizes):>5}"
          f"{round(sum(sizes) / len(sizes)):>5}{max(sizes):>5}"
          f"{round(100 * sum(bool(c['section']) for c in all_chunks) / len(all_chunks)):>6}%")
    print(f"\n{len(all_chunks)} chunks from {len(stats)} documents -> {OUT.relative_to(ROOT)}")
    if SHORT_PAGES:
        print(f"{len(SHORT_PAGES)} pages skipped (under {MIN_REAL_WORDS} real words after cleaning):")
        for s in SHORT_PAGES:
            print(f"  {s}")
    return 0


def run_sample(n: int, seed: int) -> int:
    if not OUT.exists():
        print(f"{OUT.relative_to(ROOT)} not found - run `python -m src.ingestion.chunk` first.", file=sys.stderr)
        return 1
    with OUT.open(encoding="utf-8") as f:
        chunks = [json.loads(line) for line in f]
    for c in random.Random(seed).sample(chunks, min(n, len(chunks))):
        print(f"\n=== {c['chunk_id']}  section: {c['section'] or '-'}  ({c['n_words']} words) ===\n{c['text']}")
    return 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sample", type=int, metavar="N", help="print N random chunks instead of building")
    ap.add_argument("--seed", type=int, default=11, help="random seed for --sample (default 11)")
    args = ap.parse_args(argv)
    return run_sample(args.sample, args.seed) if args.sample else run_chunk()


if __name__ == "__main__":
    sys.exit(main())
