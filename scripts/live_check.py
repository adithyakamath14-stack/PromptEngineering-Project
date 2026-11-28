"""Day 14 (Gate G3): live end-to-end check of the running API with the real models and the real LLM.

    python scripts/live_check.py                      # uses ports 8001 and 8002
    python scripts/live_check.py --port 8011 --fail-port 8012

It starts its own uvicorn servers and stops them afterwards:
 1. normal server, answer cache OFF: 20 /ask requests timed (median, p90, max), each response checked
    (shape, citations match the answer text, official URLs), then jurisdiction/category filter checks;
 2. server with an invalid GEMINI_API_KEY: /ask must return 503 "llm_unavailable" with passages.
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


class Server:
    def __init__(self, port: int, env: dict, log):
        if port_busy(port):
            raise RuntimeError(f"port {port} is already in use - pass another --port / --fail-port")
        self.base = f"http://127.0.0.1:{port}"
        self.port = port
        self.proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "backend.app.main:app", "--port", str(port)],
                                     cwd=ROOT, env={**os.environ, "PYTHONIOENCODING": "utf-8", **env},
                                     stdout=log, stderr=subprocess.STDOUT)

    def wait(self, seconds: int = 240) -> float:
        t0 = time.perf_counter()
        while time.perf_counter() - t0 < seconds:
            if self.proc.poll() is not None:
                raise RuntimeError(f"server on port {self.port} exited; see {LOG}")
            try:
                if call(self.base, "/health", timeout=3)[0] == 200:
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


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8001)
    ap.add_argument("--fail-port", type=int, default=8002)
    args = ap.parse_args()
    evalq = {q["qid"]: q for q in json.loads((ROOT / "data/eval/test_questions.json").read_text(encoding="utf-8"))}
    report: dict = {"created": time.strftime("%Y-%m-%d %H:%M:%S"), "requests": [], "filters": [], "failure": {}}
    ok = True
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("w", encoding="utf-8") as log:
        servers: list[Server] = []
        try:
            main_srv = Server(args.port, {"ANSWER_CACHE_SIZE": "0"}, log)
            servers.append(main_srv)
            report["startup_s"] = round(main_srv.wait(), 1)
            print(f"server ready in {report['startup_s']}s; timing {len(TIMED)} requests (cache off)")
            for qid in TIMED:
                t = time.perf_counter()
                status, body = call(main_srv.base, "/ask", {"question": evalq[qid]["question"]})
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
                status, resp = call(main_srv.base, "/ask", body)
                good = status == 200 and bool(resp["citations"]) and all(rule(c) for c in resp["citations"])
                ok &= good
                report["filters"].append({"filter": label, "status": status, "ok": good,
                                          "cited": [f"{c['doc_id']} p.{c['page']}" for c in resp.get("citations", [])]})
                print(f"filter {label}: {'OK' if good else 'FAIL'} {report['filters'][-1]['cited']}")

            bad = Server(args.fail_port, {"GEMINI_API_KEY": "invalid-key-for-failure-test"}, log)
            servers.append(bad)
            bad.wait()
            t = time.perf_counter()
            status, resp = call(bad.base, "/ask", {"question": evalq["Q25"]["question"]})
            good = (status == 503 and resp.get("error") == "llm_unavailable" and bool(resp.get("citations"))
                    and "disclaimer" in resp and "invalid-key" not in json.dumps(resp))
            ok &= good
            report["failure"] = {"status": status, "error": resp.get("error"),
                                 "passages": len(resp.get("citations", [])),
                                 "ms": round(1000 * (time.perf_counter() - t)), "ok": good}
            print(f"LLM failure: {'OK' if good else 'FAIL'} {report['failure']}")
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
    report["passed"] = bool(ok)
    OUT.write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"LIVE CHECK {'PASSED' if ok else 'FAILED'} -> {OUT.relative_to(ROOT)}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
