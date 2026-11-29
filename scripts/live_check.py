"""Day 14 (Gate G3): live end-to-end check of the running API with the real models and the real LLM.

    python scripts/live_check.py                      # uses ports 8011 and 8012
    python scripts/live_check.py --port 9001 --fail-port 9002

It starts its own uvicorn servers and stops them afterwards:
 1. normal server, answer cache OFF: 20 /ask requests timed (median, p90, max), each response checked
    (shape, citations match the answer text, official URLs), then jurisdiction/category filter checks;
 2. server with an invalid GEMINI_API_KEY: /ask must return 503 "llm_unavailable" with passages;
 3. privacy (Day 24): /ask without consent is refused; the audit log of this run has one entry per request and
    no question text; the server log has no question, API key or access line.
Writes data/eval/latency_day14.json. Uses about 25 Gemini requests. Exit code 0 only if every check passes.
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.rag.citations import parse_citations  # noqa: E402

TIMED = ["Q01", "Q02", "Q04", "Q05", "Q07", "Q09", "Q11", "Q14", "Q16", "Q19",
         "Q21", "Q25", "Q26", "Q29", "Q31", "Q35", "Q12", "Q13", "Q38", "Q40"]
OUT = ROOT / "data" / "eval" / "latency_day14.json"
LOG = ROOT / "data" / "processed" / "live_check_server.log"
AUDIT = ROOT / "data" / "processed" / "live_check_audit.jsonl"       # this run only, not the real audit log


def port_busy(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def call(base: str, path: str, body: dict | None = None, timeout: float = 240) -> tuple[int, dict]:
    req = urllib.request.Request(base + path, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8"))


def ask(server: "Server", body: dict) -> tuple[int, dict]:
    return call(server.base, "/ask", {"consent_version": server.consent, **body})


class Server:
    def __init__(self, port: int, env: dict, log):
        if port_busy(port):
            raise RuntimeError(f"port {port} is already in use - pass another --port / --fail-port")
        self.base = f"http://127.0.0.1:{port}"
        self.port, self.consent = port, ""
        self.proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "backend.app.main:app", "--port", str(port)],
                                     cwd=ROOT, env={**os.environ, "PYTHONIOENCODING": "utf-8",
                                                    "AUDIT_LOG": "1", "AUDIT_PATH": str(AUDIT),
                                                    "ASK_RATE_PER_MIN": "0", **env},
                                     stdout=log, stderr=subprocess.STDOUT)

    def wait(self, seconds: int = 240) -> float:
        t0 = time.perf_counter()
        while time.perf_counter() - t0 < seconds:
            if self.proc.poll() is not None:
                raise RuntimeError(f"server on port {self.port} exited; see {LOG}")
            try:
                if call(self.base, "/health", timeout=3)[0] == 200:
                    self.consent = call(self.base, "/privacy", timeout=10)[1]["version"]
                    return time.perf_counter() - t0
            except (urllib.error.URLError, OSError):
                pass
            time.sleep(1)
        raise RuntimeError(f"server on port {self.port} not ready after {seconds}s; see {LOG}")

    def stop(self) -> None:
        self.proc.terminate()
        try:
            self.proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            self.proc.kill()


def check_response(status: int, body: dict) -> list[str]:
    """Problems with one /ask response (empty list = fine)."""
    if status != 200:
        return [f"HTTP {status}: {body.get('error')}"]
    problems = [f"missing field {k}" for k in
                ("answer", "sufficient_evidence", "citations", "disclaimer", "latency_ms", "mode") if k not in body]
    cited = set(parse_citations(body.get("answer", "")))
    listed = {(c["doc_id"], c["page"]) for c in body.get("citations", [])}
    if body.get("sufficient_evidence") and not listed:
        problems.append("answered without citations")
    if cited != listed:
        problems.append(f"citations list differs from answer text: text {sorted(cited)} list {sorted(listed)}")
    if not body.get("sufficient_evidence") and listed:
        problems.append("refusal carries citations")
    problems += [f"bad url for {c['doc_id']}" for c in body.get("citations", []) if not c["url"].startswith("http")]
    return problems


def privacy_problems(questions: list[str], requests: int) -> list[str]:
    """FR-P2/P3 on what this run wrote."""
    audit = AUDIT.read_text(encoding="utf-8") if AUDIT.exists() else ""
    server_log = LOG.read_text(encoding="utf-8", errors="replace")
    entries = [json.loads(x) for x in audit.splitlines()]
    problems = []
    if len(entries) != requests:
        problems.append(f"{len(entries)} audit entries for {requests} requests")
    if any("question" in e for e in entries):
        problems.append("question stored without consent")
    if any(q in audit or q in server_log for q in questions):
        problems.append("question text found in the audit or server log")
    key = os.environ.get("GEMINI_API_KEY", "")
    if (key and (key in audit or key in server_log)) or "AIza" in server_log + audit:
        problems.append("API key found in a log")
    if '"POST /ask' in server_log:
        problems.append("access log with client addresses is on")
    return problems


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8011)
    ap.add_argument("--fail-port", type=int, default=8012)
    args = ap.parse_args()
    evalq = {q["qid"]: q for q in json.loads((ROOT / "data/eval/test_questions.json").read_text(encoding="utf-8"))}
    report: dict = {"created": time.strftime("%Y-%m-%d %H:%M:%S"), "requests": [], "filters": [], "failure": {}}
    ok = True
    sent: list[str] = []
    LOG.parent.mkdir(parents=True, exist_ok=True)
    AUDIT.unlink(missing_ok=True)
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
    except ImportError:
        pass
    with LOG.open("w", encoding="utf-8") as log:
        servers: list[Server] = []
        try:
            main_srv = Server(args.port, {"ANSWER_CACHE_SIZE": "0"}, log)
            servers.append(main_srv)
            report["startup_s"] = round(main_srv.wait(), 1)
            print(f"server ready in {report['startup_s']}s; timing {len(TIMED)} requests (cache off)")
            for qid in TIMED:
                t = time.perf_counter()
                sent.append(evalq[qid]["question"])
                status, body = ask(main_srv, {"question": sent[-1]})
                wall = round(1000 * (time.perf_counter() - t))
                problems = check_response(status, body)
                ok &= not problems
                rec = {"qid": qid, "answerable": evalq[qid]["answerable"], "status": status, "wall_ms": wall,
                       "server_ms": body.get("latency_ms"), "sufficient": body.get("sufficient_evidence"),
                       "citations": len(body.get("citations", [])), "problems": problems}
                report["requests"].append(rec)
                print(f"  {qid} {status} {wall:>6} ms sufficient={rec['sufficient']!s:5} cit={rec['citations']} "
                      f"{'; '.join(problems)}", flush=True)

            for body, rule, label in (
                    ({"question": "What must patent applicants disclose about genetic resources?",
                      "jurisdiction": "INTL"}, lambda c: c["jurisdiction"] == "INTL", "jurisdiction=INTL"),
                    ({"question": "How long is a trademark registration valid and can it be renewed?",
                      "category": "trademark"}, lambda c: c["doc_id"] in ("IP-004", "IP-005"), "category=trademark")):
                sent.append(body["question"])
                status, resp = ask(main_srv, body)
                good = status == 200 and bool(resp["citations"]) and all(rule(c) for c in resp["citations"])
                ok &= good
                report["filters"].append({"filter": label, "status": status, "ok": good,
                                          "cited": [f"{c['doc_id']} p.{c['page']}" for c in resp.get("citations", [])]})
                print(f"filter {label}: {'OK' if good else 'FAIL'} {report['filters'][-1]['cited']}")

            bad = Server(args.fail_port, {"GEMINI_API_KEY": "invalid-key-for-failure-test"}, log)
            servers.append(bad)
            bad.wait()
            t = time.perf_counter()
            sent.append(evalq["Q25"]["question"])
            status, resp = ask(bad, {"question": sent[-1]})
            good = (status == 503 and resp.get("error") == "llm_unavailable" and bool(resp.get("citations"))
                    and "disclaimer" in resp and "invalid-key" not in json.dumps(resp))
            ok &= good
            report["failure"] = {"status": status, "error": resp.get("error"),
                                 "passages": len(resp.get("citations", [])),
                                 "ms": round(1000 * (time.perf_counter() - t)), "ok": good}
            print(f"LLM failure: {'OK' if good else 'FAIL'} {report['failure']}")
            status, resp = call(bad.base, "/ask", {"question": sent[-1], "store_question": True})
            good = status == 403 and resp.get("error") == "consent_required"
            ok &= good
            report["no_consent"] = {"status": status, "ok": good}
            sent.append(sent[-1])
            print(f"without consent: {'OK' if good else 'FAIL'} (HTTP {status})")
        except RuntimeError as e:
            print(f"[FAIL] {e}", file=sys.stderr)
            ok = False
        finally:
            for s in servers:
                s.stop()
    answered = [r["wall_ms"] for r in report["requests"] if r["status"] == 200]
    if answered:
        srt = sorted(answered)
        report["latency"] = {"n": len(answered), "median_ms": round(statistics.median(answered)),
                             "p90_ms": srt[int(0.9 * (len(srt) - 1))], "max_ms": srt[-1],
                             "nfr1_median_under_6s": statistics.median(answered) < 6000}
        print(f"latency over {len(answered)} successful requests: {report['latency']}")
        ok &= report["latency"]["nfr1_median_under_6s"]
    time.sleep(1)
    for p in (args.port, args.fail_port):
        if port_busy(p):
            print(f"[WARN] port {p} still in use after stopping the server", file=sys.stderr)
    report["privacy_problems"] = privacy_problems(sent, len(sent))
    ok &= not report["privacy_problems"]
    print(f"privacy checks on {len(sent)} requests: {report['privacy_problems'] or 'OK'}")
    report["passed"] = bool(ok)
    OUT.write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"LIVE CHECK {'PASSED' if ok else 'FAILED'} -> {OUT.relative_to(ROOT)}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
