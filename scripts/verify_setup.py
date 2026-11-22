"""Day 1: check every teammate's environment is ready.

Run from the project root:
    python scripts/verify_setup.py
"""
import importlib
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PACKAGES = [
    # (import name, pip name, needed in week)
    ("pymupdf", "pymupdf", 1),
    ("pandas", "pandas", 1),
    ("sklearn", "scikit-learn", 1),
    ("numpy", "numpy", 1),
    ("dotenv", "python-dotenv", 1),
    ("sentence_transformers", "sentence-transformers", 2),
    ("chromadb", "chromadb", 2),
    ("google.genai", "google-genai", 2),
    ("fastapi", "fastapi", 2),
    ("uvicorn", "uvicorn", 2),
]

REQUIRED_DIRS = [
    "data/raw/india/ayush", "data/raw/india/ipindia", "data/raw/india/nba",
    "data/raw/india/tkdl", "data/raw/international/wipo",
    "data/processed", "data/eval", "src/ingestion", "src/retrieval",
    "src/rag", "backend/app", "frontend",
]


def main() -> int:
    ok = True
    print(f"Python {sys.version.split()[0]}")
    if sys.version_info < (3, 10):
        print("  [FAIL] Python 3.10+ required")
        ok = False

    print("\nPackages:")
    for mod, pip_name, week in PACKAGES:
        try:
            importlib.import_module(mod)
            print(f"  [OK]   {pip_name}")
        except ImportError:
            tag = "FAIL" if week == 1 else "WARN"
            print(f"  [{tag}] {pip_name} missing (needed in week {week}) -> pip install {pip_name}")
            if week == 1:
                ok = False

    print("\nTools:")
    print(f"  [{'OK' if shutil.which('tesseract') else 'WARN'}] tesseract (only needed for scanned PDFs)")
    print(f"  [{'OK' if shutil.which('node') else 'WARN'}] node (needed in week 3 for React)")
    print(f"  [{'OK' if shutil.which('git') else 'FAIL'}] git")

    print("\nFolders:")
    for d in REQUIRED_DIRS:
        exists = (ROOT / d).is_dir()
        print(f"  [{'OK' if exists else 'FAIL'}] {d}")
        ok = ok and exists

    env = ROOT / ".env"
    print(f"\n.env: {'found' if env.exists() else 'not found (copy .env.example to .env before Day 11)'}")

    print("\nRESULT:", "READY for Week 1" if ok else "FIX the [FAIL] items above")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
