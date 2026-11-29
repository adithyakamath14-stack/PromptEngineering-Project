"""Day 24 (FR-P2): a request audit log without personal data, one JSON object per line.

An entry holds the time, endpoint, filters, outcome, cited pages and latency - no address, no browser details, no
product details. The question text is stored only when the caller passes it (the user ticked the box), with email
addresses and long numbers masked; its entry id is what the user can later send to erase the text. Entries older
than the retention period are removed at start-up and on the first write of each day.

One server process only: the lock does not protect against a second process writing the same file.
"""
from __future__ import annotations

import json
import logging
import os
import re
import uuid
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Lock

log = logging.getLogger("ip_sakti.audit")

MASKS = (
    (re.compile(r"[^\s@<>,;]+@[^\s@<>,;]+\.[^\s@<>,;]+"), "[email]"),
    (re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b", re.IGNORECASE), "[id]"),     # the pattern of an Indian PAN
    (re.compile(r"\+?\d(?:[\s-]?\d){8,}"), "[number]"),                 # 9 or more digits: phone, Aadhaar, account
)


def mask(text: str) -> str:
    """Best effort only: names, addresses and anything else free-form are not recognised."""
    for pattern, replacement in MASKS:
        text = pattern.sub(replacement, text)
    return text


def _now() -> datetime:
    return datetime.now(timezone.utc)


class AuditLog:
    def __init__(self, path: Path | None, retention_days: int, clock: Callable[[], datetime] = _now):
        self.path, self.retention_days, self.clock = path, retention_days, clock      # path None = switched off
        self._lock, self._purged_on = Lock(), None

    def write(self, question: str | None = None, **fields) -> str | None:
        """Append one entry. Returns its id if the question text was stored, otherwise None. Never raises."""
        if self.path is None:
            return None
        now = self.clock()
        entry = {"ts": now.isoformat(timespec="seconds"), "id": uuid.uuid4().hex, **fields}
        if question:
            entry["question"] = mask(question)
        try:
            with self._lock:
                if self._purged_on != now.date():
                    self._rewrite(lambda e: e)
                    self._purged_on = now.date()
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with self.path.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except OSError as e:                                  # a full disk must not stop the service
            log.warning("audit entry not written: %s", type(e).__name__)
            return None
        return entry["id"] if question else None

    def purge(self) -> None:
        if self.path is None:
            return
        try:
            with self._lock:
                self._rewrite(lambda e: e)
                self._purged_on = self.clock().date()
        except OSError as e:
            log.warning("audit log not purged: %s", type(e).__name__)

    def erase(self, ids: list[str]) -> int:
        """Remove the question text of these entries. Raises OSError if the file cannot be rewritten."""
        if self.path is None:
            return 0
        wanted, erased = set(ids), 0

        def drop_question(entry: dict) -> dict:
            nonlocal erased
            if entry.get("id") in wanted and "question" in entry:
                erased += 1
                return {k: v for k, v in entry.items() if k != "question"}
            return entry

        with self._lock:
            self._rewrite(drop_question)
        return erased

    def _rewrite(self, change: Callable[[dict], dict]) -> None:
        """Apply `change` to every entry still inside the retention period; unreadable lines are dropped."""
        if not self.path.exists():
            return
        cutoff = self.clock() - timedelta(days=self.retention_days)
        kept = []
        for line in self.path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                entry = json.loads(line)
                if datetime.fromisoformat(entry["ts"]) < cutoff:
                    continue
            except (ValueError, KeyError, TypeError):
                continue
            kept.append(json.dumps(change(entry), ensure_ascii=False))
        temp = self.path.with_name(self.path.name + ".tmp")
        temp.write_text("".join(f"{x}\n" for x in kept), encoding="utf-8")
        os.replace(temp, self.path)
