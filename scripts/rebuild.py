"""Rebuild everything derived from the PDFs, in order, stopping at the first failure.

    python scripts/rebuild.py            # check sources -> extract -> chunk -> evaluate TF-IDF
    python scripts/rebuild.py --embed    # also: embeddings (~5 min on CPU) -> ChromaDB -> check
    python scripts/rebuild.py --no-eval  # skip the evaluation step

Run after changing data/sources.csv, any PDF, or the ingestion code.
"""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STEPS = [
    ("check sources", [sys.executable, "scripts/check_sources.py"]),
    ("extract pages", [sys.executable, "-m", "src.ingestion.extract"]),
    ("chunk", [sys.executable, "-m", "src.ingestion.chunk"]),
    ("evaluate TF-IDF", [sys.executable, "-m", "src.retrieval.evaluate"]),
]
EMBED_STEPS = [
    ("embed chunks", [sys.executable, "-m", "src.retrieval.embed"]),
    ("build ChromaDB", [sys.executable, "-m", "src.retrieval.vector_store", "build"]),
    ("check ChromaDB", [sys.executable, "-m", "src.retrieval.vector_store", "check"]),
]


def main() -> int:
    steps = STEPS + (EMBED_STEPS if "--embed" in sys.argv else [])
    steps = [s for s in steps if not ("--no-eval" in sys.argv and s[0].startswith("evaluate"))]
    t_all = time.perf_counter()
    for name, cmd in steps:
        print(f"\n===== {name}: {' '.join(cmd[1:])}", flush=True)
        t = time.perf_counter()
        rc = subprocess.run(cmd, cwd=ROOT).returncode
        if rc != 0:
            print(f"\n[FAIL] {name} exited with {rc} - stopping.", file=sys.stderr)
            return rc
        print(f"----- {name} ok ({time.perf_counter() - t:.1f}s)", flush=True)
    print(f"\nRebuild finished in {time.perf_counter() - t_all:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
