"""Day 22: open every link in data/links.csv once and report what came back (SRS FR-H3).

    python scripts/check_links.py            # report only
    python scripts/check_links.py --write    # also record status code, page title and date in the file

A person (or the log) decides `status`: only rows marked `verified` are shown to users. A site that refuses
automated requests is not retried or worked around; verify such a link by hand in a browser.
"""
from __future__ import annotations

import argparse
import csv
import html
import io
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LINKS = ROOT / "data" / "links.csv"
AGENT = "link-check/1.0"


def fetch(url: str, timeout: float = 30) -> tuple[str, str]:
    """-> (HTTP status or error name, page title)."""
    req = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "text/html,application/pdf,*/*"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            kind = r.headers.get("Content-Type", "")
            body = r.read(300_000)
            if "pdf" in kind:
                return str(r.status), "(PDF)"
            m = re.search(rb"<title[^>]*>(.*?)</title>", body, re.IGNORECASE | re.DOTALL)
            title = " ".join(html.unescape(m.group(1).decode("utf-8", "replace")).split()) if m else ""
            return str(r.status), title[:120]
    except urllib.error.HTTPError as e:
        return str(e.code), ""
    except (urllib.error.URLError, OSError, ValueError) as e:
        return type(getattr(e, "reason", e)).__name__, ""


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write", action="store_true", help="record the results in data/links.csv")
    args = ap.parse_args(argv)
    rows = list(csv.DictReader(io.StringIO(LINKS.read_text(encoding="utf-8"))))
    bad = 0
    for r in rows:
        code, title = fetch(r["url"])
        print(f"{r['link_id']:<18} {r['status']:<10} {code:<16} {title}")
        bad += r["status"] == "verified" and code != "200"
        if args.write:
            r["http_status"], r["page_title"], r["checked_on"] = code, title, date.today().isoformat()
        time.sleep(1)
    if args.write:
        out = io.StringIO()
        w = csv.DictWriter(out, fieldnames=list(rows[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
        LINKS.write_text(out.getvalue(), encoding="utf-8", newline="")
    print(f"\n{len(rows)} links; verified links that did not answer 200: {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
