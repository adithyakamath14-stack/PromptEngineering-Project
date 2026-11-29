"""Day 1-2: validate the source registry (data/sources.csv) against the PDFs on disk.

For every registered document it checks: required metadata present, a PDF exists
at local_path, the PDF opens, page count, whether it has a text layer (or needs OCR),
and a SHA-256 hash so the team can prove which exact file was indexed.

Run from the project root:
    python scripts/check_sources.py
Writes: data/sources_report.csv
"""
import csv
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "data" / "sources.csv"
REPORT = ROOT / "data" / "sources_report.csv"

REQUIRED = ["doc_id", "title", "authority", "jurisdiction", "category", "official_url"]
VALID_JURISDICTIONS = {"IN", "INTL"}
VALID_STATUS = {"to_verify", "verified", "rejected"}

try:
    import pymupdf as fitz  # PyMuPDF
except ImportError:
    fitz = None


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def inspect_pdf(path: Path) -> dict:
    info = {"pages": "", "text_layer": "", "error": ""}
    if fitz is None:
        info["error"] = "pymupdf not installed"
        return info
    try:
        with fitz.open(path) as doc:
            info["pages"] = doc.page_count
            sample = range(min(10, doc.page_count))      # covers and blank pages come first in booklets
            chars = sum(len(doc[i].get_text().strip()) for i in sample)
            info["text_layer"] = "yes" if chars > 200 else "no (needs OCR)"
    except Exception as e:  # corrupted / encrypted / not really a PDF
        info["error"] = f"cannot open: {e}"
    return info


def resolve_pdf(local_path: str) -> Path | None:
    """local_path may point at a file or at a folder; a folder is resolved to <folder>/<doc_id>.pdf."""
    if not local_path:
        return None
    p = ROOT / local_path
    if p.is_file():
        return p
    return None


def main() -> int:
    if not REGISTRY.exists():
        print(f"Registry not found: {REGISTRY}")
        return 1

    with REGISTRY.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    seen, out, problems = set(), [], 0
    for r in rows:
        issues = []
        for col in REQUIRED:
            if not (r.get(col) or "").strip():
                issues.append(f"missing {col}")
        if r["doc_id"] in seen:
            issues.append("duplicate doc_id")
        seen.add(r["doc_id"])
        if r.get("jurisdiction") not in VALID_JURISDICTIONS:
            issues.append("bad jurisdiction")
        if r.get("status") not in VALID_STATUS:
            issues.append("bad status")
        if not (r.get("date") or "").strip():
            issues.append("no publication/amendment date")

        lp = (r.get("local_path") or "").strip()
        pdf = resolve_pdf(lp)
        if pdf is None and lp and (ROOT / lp).is_dir():
            guess = ROOT / lp / f"{r['doc_id']}.pdf"
            pdf = guess if guess.is_file() else None

        rec = {"doc_id": r["doc_id"], "title": r["title"], "file": "", "pages": "",
               "text_layer": "", "sha256": "", "issues": ""}
        if pdf is None:
            issues.append("PDF not downloaded yet")
        else:
            rec["file"] = str(pdf.relative_to(ROOT))
            info = inspect_pdf(pdf)
            rec.update(pages=info["pages"], text_layer=info["text_layer"], sha256=sha256(pdf))
            if info["error"]:
                issues.append(info["error"])
            elif str(info["text_layer"]).startswith("no"):
                issues.append("no text layer - needs OCR")
        if r.get("status") == "verified" and issues:
            problems += 1
        rec["issues"] = "; ".join(issues)
        out.append(rec)

    with REPORT.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
        w.writeheader()
        w.writerows(out)

    downloaded = sum(1 for o in out if o["file"])
    ocr = sum(1 for o in out if o["text_layer"].startswith("no"))
    verified = sum(1 for r in rows if r.get("status") == "verified")
    print(f"Registered documents : {len(rows)}")
    print(f"PDFs on disk         : {downloaded}")
    print(f"Need OCR             : {ocr}")
    print(f"Marked verified      : {verified}")
    print(f"Verified-with-issues : {problems}")
    print(f"\nDetails -> {REPORT.relative_to(ROOT)}")
    for o in out:
        flag = "OK " if not o["issues"] else ".. "
        print(f"  {flag}{o['doc_id']:<9} {o['issues'] or str(o['pages']) + ' pages'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
