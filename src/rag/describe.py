"""FR-D3..D5: what a product description says, found with fixed word patterns. No language model.

The patterns only point at lines of the user's own text. They suggest an answer to a classification question when
the wording is plain, and the user confirms it; they never classify. Statements about the law are the verified rules
of classify.py (FR-C3).

    python -m src.rag.describe path/to/description.pdf
"""
from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from src.rag import classify
from src.rag import rules as engine
from src.rag.prompt import DISCLAIMER

MAX_EVIDENCE = 3
MAX_LINE = 220
NEGATION_WINDOW = 60


def words(pattern: str) -> re.Pattern:
    return re.compile(rf"\b(?:{pattern})\b", re.IGNORECASE)


RE_NEGATION = words(r"no|not|never|without|nor|neither|cannot|isn't|doesn't|free (?:from|of)")
RE_SPLIT = re.compile(r"(?<=[.!?;])\s+(?=[A-Z0-9(•\-])")
RE_NEW_ITEM = re.compile(r"^(?:[•▪◦*\-–]|\d{1,2}[.)]\s|[A-Z][A-Za-z /()&-]{0,30}:)")

CLAIM = words(r"treats|to treat|treatment (?:of|for)|cures?|curing|reliev(?:es?|ing)|relief (?:of|from)|heals?|"
              r"indicated (?:for|in)|management of|remedy for|prevents? \w+ disease")
USE = {
    "treat": CLAIM,
    "health": words(r"immunity|general health|health (?:supplement|tonic)|promot\w+ (?:health|strength|wellness|"
                    r"vitality)|wellness|rejuvenat\w+|stamina|vitality|rasayana"),
    "food": words(r"food (?:product|item)|health food|edible|beverage|snack|dietary|ayurveda aaha?ra|"
                  r"consumed as food|eaten as"),
    "beauty": words(r"cosmetic|skin ?care|hair ?care|face ?(?:wash|pack|cream|serum)|shampoo|soap|body lotion|"
                    r"toothpaste|moisturi[sz]\w+|beautif\w+|complexion|cleanser"),
}
PARENTERAL = words(r"injections?|injectable|parenteral(?:ly)?|intravenous(?:ly)?|intramuscular(?:ly)?|subcutaneous")
NOT_PARENTERAL = words(r"oral(?:ly)?|tablets?|capsules?|syrup|churna|powder|topical(?:ly)?|external use|ointment|"
                       r"applied (?:to|on)|taken with")
# Only plain wording pre-selects how the formula relates to the books; the rest is shown for the user to judge.
BASIS_PLAIN = {
    "exact": words(r"classical (?:formulation|preparation|recipe|medicine)|exactly (?:as|according to)"),
    "fraction": words(r"(?:purified|standardi[sz]ed) fraction|(?:four|4) (?:bio-?active|phytochemical) compounds"),
}
BASIS_HINT = words(r"extracts?|proprietary (?:formulation|blend|medicine)|our own (?:formulation|blend)|"
                   r"new combination|samhita|authoritative books?")
CHANGE = {"new_form": words(r"new dosage form"), "new_use": words(r"new (?:indication|therapeutic use)")}
FOOD_EXCLUDED = words(r"bhasma|pishti|metal[- ]based|narcotic|psychotropic")


@dataclass(frozen=True)
class Line:
    page: int
    text: str


def lines_of(pages: list[str]) -> list[Line]:
    """Sentences and list items; wrapped lines of one sentence are joined."""
    out = []
    for number, page in enumerate(pages, 1):
        for block in page.split("\n\n"):
            items: list[str] = []
            for raw in (r.strip() for r in block.splitlines()):
                if not raw:
                    continue
                if items and not RE_NEW_ITEM.match(raw):
                    items[-1] += " " + raw
                else:
                    items.append(raw)
            for item in items:
                out += [Line(number, s.strip()) for s in RE_SPLIT.split(" ".join(item.split())) if s.strip()]
    return out


def negated(text: str, at: int) -> bool:
    """"not intended to treat" and "no bhasma" do not count."""
    before = re.split(r"[;.]|\bbut\b", text[max(0, at - NEGATION_WINDOW):at])[-1]
    return bool(RE_NEGATION.search(before))


def find(lines: list[Line], pattern: re.Pattern) -> list[Line]:
    return [ln for ln in lines if any(not negated(ln.text, m.start()) for m in pattern.finditer(ln.text))]


def quote(line: Line, pattern: re.Pattern | None = None) -> dict:
    """The line, shortened around the match if it is very long."""
    text = line.text
    if len(text) > MAX_LINE:
        match = pattern.search(text) if pattern else None
        start = max(0, (match.start() if match else 0) - MAX_LINE // 3)
        text = ("… " if start else "") + text[start:start + MAX_LINE].strip() + " …"
    return {"page": line.page, "text": text}


def evidence(lines: list[Line], *patterns: re.Pattern) -> list[dict]:
    seen: dict[Line, dict] = {}
    for pattern in patterns:
        for line in find(lines, pattern):
            seen.setdefault(line, quote(line, pattern))
    return sorted(seen.values(), key=lambda e: e["page"])[:MAX_EVIDENCE]


def only_match(lines: list[Line], options: dict[str, re.Pattern]) -> tuple[str | None, list[dict]]:
    """The option whose words appear, if exactly one does; the evidence of all that do."""
    hit = [option for option, pattern in options.items() if find(lines, pattern)]
    found = evidence(lines, *(options[o] for o in hit)) if hit else []
    return (hit[0] if len(hit) == 1 else None), found


def suggestions(lines: list[Line]) -> dict:
    out = {}

    def add(question: str, option: str | None, found: list[dict]) -> None:
        if found:
            out[question] = {"option": option, "evidence": found}

    add("use", *only_match(lines, USE))
    if find(lines, PARENTERAL):
        add("route", "yes", evidence(lines, PARENTERAL))
    else:
        add("route", "no", evidence(lines, NOT_PARENTERAL))
    basis, found = only_match(lines, BASIS_PLAIN)
    add("basis", basis, found or evidence(lines, BASIS_HINT))
    add("change", *only_match(lines, CHANGE))
    add("food_excluded", "yes", evidence(lines, FOOD_EXCLUDED))
    return out


@dataclass(frozen=True)
class Topic:
    id: str
    title: str
    note: str
    pattern: re.Pattern
    rules: tuple
    question: str                 # sent to /ask by the user; fixed, so it holds nothing from the PDF
    jurisdiction: str = "IN"
    category: str | None = None


TOPICS = (
    Topic("claims", "Health or disease claims",
          "The description says the product acts on a disease or condition. Check what may be claimed on a label or in "
          "an advertisement before using this wording.",
          CLAIM, (), "Which advertisements about drugs that claim to cure diseases are prohibited in India?",
          category="advertising_labelling"),
    Topic("biological", "Plants and other biological material",
          "Using an Indian biological resource can bring duties under the Biological Diversity Act. The "
          "benefit-sharing checklist asks the questions that decide them.",
          words(r"herbs?|herbal|plants?|roots?|leaf|leaves|bark|seeds?|fruits?|flowers?|rhizomes?|extracts?|"
                r"botanicals?"),
          ("abs_foreign", "abs_indian", "abs_exempt", "abs_cert", "abs_ip"),
          "Who must give intimation or get approval before using an Indian biological resource commercially?",
          category="biodiversity_abs"),
    Topic("patent", "Patents and traditional knowledge",
          "The description mentions traditional sources, novelty or patents. Talk to a patent professional before "
          "making the description public.",
          words(r"patents?|patented|invention|invented|novel|innovati\w+|new process|traditional|classical|ancient|"
                r"samhita|charaka|sushruta|vaidyas?"),
          ("ip_tk", "ip_admixture", "ip_source"),
          "Can a formulation based on traditional knowledge be patented in India?", category="patent"),
    Topic("brand", "Brand name",
          "The description mentions a brand or product name.",
          re.compile(r"\b(?:brand(?: name|ed)?|trade ?mark|trade name|product name)\b|[™®]", re.IGNORECASE),
          ("ip_trademark",),
          "Can a person claiming to be the proprietor of a trade mark used or proposed to be used apply to the "
          "Registrar to register it?", category="trademark"),
    Topic("export", "Selling outside India",
          "The description mentions export or a foreign market. The documents here cover only a few foreign rules.",
          words(r"exports?|exported|exporting|overseas|foreign markets?|international markets?|europe(?:an)?|USA|"
                r"united states"),
          (), "What does the European Union require to register a traditional herbal medicinal product?",
          jurisdiction="INTL"),
)


def topics(lines: list[Line], verified: dict[str, dict]) -> list[dict]:
    out = []
    for topic in TOPICS:
        found = evidence(lines, topic.pattern)
        if not found:
            continue
        cited = engine.cited_reply("checklist", (("ip" if topic.id != "biological" else "abs", topic.rules),),
                                   classify.R, verified)
        out.append({"id": topic.id, "title": topic.title, "note": topic.note, "evidence": found,
                    "statements": cited["statements"], "citations": cited["citations"], "notices": cited["notices"],
                    "question": topic.question, "jurisdiction": topic.jurisdiction, "category": topic.category})
    return out


def describe(pages: list[str], verified: dict[str, dict]) -> dict:
    """The /analyze response (SRS section 6). `verified` comes from classify.verify_rules()."""
    lines = lines_of(pages)
    return {"pages": len(pages), "suggestions": suggestions(lines), "topics": topics(lines, verified),
            "disclaimer": DISCLAIMER}


def main(argv: list[str]) -> int:
    from src.ingestion.upload import UploadError, read_pdf
    from src.retrieval.corpus import load_chunks
    if len(argv) != 1:
        print("usage: python -m src.rag.describe path/to/description.pdf", file=sys.stderr)
        return 2
    try:
        pages = read_pdf(Path(argv[0]).read_bytes())
    except (OSError, UploadError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(json.dumps(describe(pages, classify.verify_rules(load_chunks())), indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
