"""FR-D1/D2: the text of a PDF the user uploads, read from memory. Nothing is written to disk or logged.

Paragraphs are separated by a blank line so that sentences are not joined across them.
"""
from __future__ import annotations

import re
from threading import Lock

import pymupdf

MAX_PDF_BYTES = 25 * 1024 * 1024
MAX_PAGES = 100
MAX_CHARS = 1_000_000         # a small file can unpack into a very large text
MIN_LETTERS = 40
RE_DEVANAGARI = re.compile(r"[ऀ-ॿ]")

_lock = Lock()               # PyMuPDF must not be used from two threads at once
pymupdf.TOOLS.mupdf_display_errors(False)      # its messages about a broken file belong in the reply, not the log


class UploadError(ValueError):
    """The message is shown to the user, so it never quotes the file."""


def read_pdf(data: bytes) -> list[str]:
    """The text of each page. Raises UploadError."""
    if b"%PDF-" not in data[:1024]:
        raise UploadError("This file is not a PDF.")
    with _lock:
        try:
            pages = _extract(data)
        except UploadError:
            raise
        except Exception:                      # PyMuPDF raises several types for damaged files
            raise UploadError("This PDF could not be read. It may be damaged.") from None
    text = "".join(pages)
    letters = sum(c.isalpha() for c in text)
    if letters < MIN_LETTERS:
        raise UploadError("No readable text was found. A scanned or photographed page cannot be read yet: "
                          "save the description as a PDF from the program it was written in.")
    if len(RE_DEVANAGARI.findall(text)) > letters / 2:
        raise UploadError("Only descriptions in English can be read in this version.")
    return pages


def _extract(data: bytes) -> list[str]:
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        if doc.needs_pass:
            raise UploadError("This PDF is protected by a password. Upload a copy without one.")
        if doc.page_count > MAX_PAGES:
            raise UploadError(f"This PDF has {doc.page_count} pages. The limit is {MAX_PAGES}.")
        pages, total = [], 0
        for page in doc:
            blocks = page.get_text("blocks", sort=True)          # (x0, y0, x1, y1, text, number, type)
            pages.append("\n\n".join(b[4].strip() for b in blocks if b[6] == 0 and b[4].strip()))
            total += len(pages[-1])
            if total > MAX_CHARS:
                raise UploadError("This PDF holds too much text. Upload only the product description.")
        return pages
