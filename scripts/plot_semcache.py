"""Phase 2: draw the semantic cache validation chart from data/eval/semcache_threshold.json.

    python scripts/tune_semcache.py      # first: measures every pair with the real bge model
    python scripts/plot_semcache.py      # writes docs/img/semcache_validation.svg
PNG for slides (light colours), with Chrome:
    chrome --headless=new --window-size=1000,730 --blink-settings=preferredColorScheme=1
           --screenshot=docs/img/semcache_validation.png docs/img/semcache_validation.svg

Plain SVG written by hand (no plotting library). Top: every question pair on the similarity axis, by group, with
the threshold. Bottom: false hits on the different-question pairs as the threshold moves. Hover a dot for its pair.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "eval" / "semcache_threshold.json"
OUT = ROOT / "docs" / "img" / "semcache_validation.svg"

W, H = 1000, 730
LEFT, RIGHT = 300, 40                      # plot area x range: LEFT .. W - RIGHT
A_TOP, ROW_H, ROWS = 128, 64, 4            # top panel: four rows of dots
A_BOTTOM = A_TOP + ROW_H * ROWS
A_MIN, A_MAX = 0.70, 1.00
B_TOP, B_BOTTOM = 498, 628                 # bottom panel: false hits by threshold
B_YMAX = 20

STYLE = """
.viz-root { --surface-1: #ffffff; --text-primary: #191919; --text-secondary: #666666; --grid: #e6e6e6;
  --s-miss: #257de0; --s-reused: #f47230; --s-blocked: #00b894; --ref: #666666; }
@media (prefers-color-scheme: dark) {
  .viz-root { --surface-1: #191919; --text-primary: #efefef; --text-secondary: #9c9c9c; --grid: #333333;
    --s-miss: #338ced; --s-reused: #e76624; --s-blocked: #00a888; --ref: #9c9c9c; }
}
.viz-root { font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }
.bg { fill: var(--surface-1); }
.title { font-size: 20px; font-weight: 650; fill: var(--text-primary); }
.sub, .axis, .note, .rowsub { font-size: 12px; fill: var(--text-secondary); }
.rowname, .label, .panel { font-size: 13px; fill: var(--text-primary); }
.rowname, .panel { font-weight: 600; }
.grid { stroke: var(--grid); stroke-width: 1; }
.ref { stroke: var(--ref); stroke-width: 1.5; stroke-dasharray: 6 4; }
.miss { fill: var(--s-miss); } .reused { fill: var(--s-reused); } .blocked { fill: var(--s-blocked); }
.mark { stroke: var(--surface-1); stroke-width: 2; }
.hit { fill: transparent; }
.line-main { fill: none; stroke: var(--text-primary); stroke-width: 2; }
.line-ctx { fill: none; stroke: var(--text-secondary); stroke-width: 1.5; }
.dot-main { fill: var(--text-primary); stroke: var(--surface-1); stroke-width: 2; }
"""


def xa(s: float) -> float:
    return LEFT + (s - A_MIN) / (A_MAX - A_MIN) * (W - RIGHT - LEFT)


def xb(t: float, lo: float, hi: float) -> float:
    return LEFT + (t - lo) / (hi - lo) * (W - RIGHT - LEFT)


def yb(n: float) -> float:
    return B_BOTTOM - min(n, B_YMAX) / B_YMAX * (B_BOTTOM - B_TOP)


def text(x, y, s, cls, anchor="start"):
    return f'<text x="{x:.1f}" y="{y:.1f}" class="{cls}" text-anchor="{anchor}">{escape(s)}</text>'


def outcome(similarity: float, guards_match: bool, threshold: float) -> str:
    """reused | blocked (similar enough, but a section, rule, form or number differs) | miss (below threshold)."""
    if similarity < threshold:
        return "miss"
    return "reused" if guards_match else "blocked"


OUTCOME_TEXT = {"miss": "not reused: below the threshold",
                "blocked": "not reused: a section, rule, form or number differs",
                "reused": "reused"}


def mark(x: float, y: float, kind: str, tip: str) -> str:
    """One pair: circle (miss), orange circle (reused) or square (blocked), with a native hover tooltip."""
    shape = (f'<rect x="{x - 5:.1f}" y="{y - 5:.1f}" width="10" height="10" rx="1.5" class="mark {kind}"/>'
             if kind == "blocked" else
             f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{5 if kind == "reused" else 4}" class="mark {kind}"/>')
    return f'<g><title>{escape(tip)}</title><circle cx="{x:.1f}" cy="{y:.1f}" r="9" class="hit"/>{shape}</g>'


def jitter(i: int) -> float:
    """A fixed vertical spread so the dense row stays readable (same picture on every run)."""
    return ((i * 37) % 13 - 6) * 3.0


def spread(xs: list[float], step: float = 7.0) -> list[float]:
    """Vertical offsets so that dots closer than 9 px on the x axis do not hide each other."""
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    off, prev, k = [0.0] * len(xs), None, 0
    for i in order:
        k = k + 1 if prev is not None and xs[i] - prev < 9 else 0
        off[i] = (k + 1) // 2 * step * (1 if k % 2 else -1)       # 0, +7, -7, +14, -14 ...
        prev = xs[i]
    return off


def legend(y: float) -> list[str]:
    out, x = [], 24
    for kind in ("miss", "blocked", "reused"):
        out.append(mark(x + 5, y - 4, kind, OUTCOME_TEXT[kind]))
        label = OUTCOME_TEXT[kind][0].upper() + OUTCOME_TEXT[kind][1:]
        out.append(text(x + 16, y, label, "label"))
        x += 16 + 6.6 * len(label) + 32
    return out


def render(d: dict) -> str:
    thr = d["chosen_threshold"]
    neg = d["negatives"]
    cases = d.get("cases", [])
    guard = [c for c in cases if c["kind"] == "guard"]
    demo = [c for c in cases if c["kind"] == "demo"]
    pos = d.get("positives", [])
    team = [p for p in pos if p.get("source") == "paraphrases.csv"]
    same = [p for p in pos if p.get("source") == "SAME_INTENT"]
    false_at = next((r["false_hits"] for r in d["table"] if abs(r["threshold"] - thr) < 1e-9), None)
    blocked = sum(outcome(c["similarity"], c["guards_match"], thr) == "blocked" for c in guard)
    guard_reused = sum(outcome(c["similarity"], c["guards_match"], thr) == "reused" for c in guard)

    o = [f'<svg xmlns="http://www.w3.org/2000/svg" class="viz-root" width="{W}" height="{H}" '
         f'viewBox="0 0 {W} {H}" role="img" aria-labelledby="t d">',
         f"<style>{STYLE}</style>",
         '<title id="t">Semantic cache validation: which question pairs get a reused answer</title>',
         f'<desc id="d">{escape(summary(d))}</desc>',
         f'<rect class="bg" width="{W}" height="{H}"/>',
         text(24, 38, "Semantic cache: which question pairs get a reused answer", "title"),
         text(24, 62, f"An answer is reused only if the two questions score at least {thr:.2f} (bge-small-en-v1.5 "
                      "similarity) AND name the same sections, rules, forms and numbers.", "sub"),
         *legend(96)]

    # ---- top panel: the pairs
    for t in [A_MIN + 0.05 * i for i in range(7)]:
        o.append(f'<line x1="{xa(t):.1f}" y1="{A_TOP - 6}" x2="{xa(t):.1f}" y2="{A_BOTTOM}" class="grid"/>')
        o.append(text(xa(t), A_BOTTOM + 18, f"{t:.2f}", "axis", "middle"))
    o.append(text(xa((A_MIN + A_MAX) / 2), A_BOTTOM + 38, "Similarity of the two questions", "axis", "middle"))
    rows = [
        ("Different eval questions", f"{neg['count']:,} pairs; must not be reused",
         f"{neg['below_near']:,} pairs below {neg['near_from']:.2f} not drawn"),
        ("Same meaning", "eval Q38 and Q66" + (f"; {len(team)} team paraphrases" if team else ""),
         "team paraphrases: not written yet" if not team else "must be reused"),
        ("Only the provision or number differs", f"{len(guard)} pairs written by Claude", "must not be reused"),
        ("Demo rewordings", f"{len(demo)} pairs written by Claude", "illustration, not a measurement"),
    ]
    for i, (name, sub1, sub2) in enumerate(rows):
        cy = A_TOP + ROW_H * i + ROW_H / 2
        if i:
            o.append(f'<line x1="24" y1="{A_TOP + ROW_H * i:.1f}" x2="{W - RIGHT}" y2="{A_TOP + ROW_H * i:.1f}" '
                     'class="grid"/>')
        o += [text(24, cy - 8, name, "rowname"), text(24, cy + 8, sub1, "rowsub"), text(24, cy + 22, sub2, "rowsub")]
    o.append(f'<line x1="{xa(thr):.1f}" y1="{A_TOP - 14}" x2="{xa(thr):.1f}" y2="{A_BOTTOM}" class="ref"/>')
    o.append(text(xa(thr) + 6, A_TOP - 4, f"threshold {thr:.2f}", "note"))

    def cy_of(row: int) -> float:
        return A_TOP + ROW_H * row + ROW_H / 2

    near = neg["near"]
    for j, r in enumerate(near):
        kind = outcome(r["similarity"], r["guards_match"], thr)
        o.append(mark(xa(r["similarity"]), cy_of(0) + jitter(j), kind,
                      f"{r['a']} / {r['b']}: {r['similarity']:.3f}, {OUTCOME_TEXT[kind]}"))
    if near:
        top = near[0]
        o.append(text(xa(top["similarity"]) + 4, A_TOP - 4,
                      f"closest different pair: {top['a']} / {top['b']}, {top['similarity']:.3f}", "note", "end"))
    for p, dy in zip(pos, spread([xa(p["similarity"]) for p in pos]), strict=True):
        kind = outcome(p["similarity"], p["guards_match"], thr)
        o.append(mark(xa(p["similarity"]), cy_of(1) + dy, kind,
                      f"{p['qid']}: {p['similarity']:.3f}, {OUTCOME_TEXT[kind]}"))
    for p in same:
        o.append(text(xa(p["similarity"]), cy_of(1) - 12, f"{p['qid'].replace('~', ' / ')}, {p['similarity']:.3f}",
                      "note", "middle"))
    for c, dy in zip(guard, spread([xa(c["similarity"]) for c in guard]), strict=True):
        kind = outcome(c["similarity"], c["guards_match"], thr)
        o.append(mark(xa(c["similarity"]), cy_of(2) + dy, kind,
                      f"{c['question_a']} | {c['question_b']}: {c['similarity']:.3f}, {OUTCOME_TEXT[kind]}"))
    gap = [c for c in guard if c["guards_match"]]          # a pair the guards cannot tell apart
    if gap:
        c = min(gap, key=lambda c: c["similarity"])
        o.append(text(xa(min(x["similarity"] for x in guard)) - 12, cy_of(2) + 4,
                      f"guards miss one pair ({c['similarity']:.3f}): only the threshold stops it", "note", "end"))
    for c, dy in zip(demo, spread([xa(c["similarity"]) for c in demo]), strict=True):
        kind = outcome(c["similarity"], c["guards_match"], thr)
        o.append(mark(xa(c["similarity"]), cy_of(3) + dy, kind,
                      f"{c['question_a']} | {c['question_b']}: {c['similarity']:.3f}, {OUTCOME_TEXT[kind]}"))
    low = [c for c in demo if c["similarity"] < thr]
    if low:
        c = min(low, key=lambda c: c["similarity"])
        o.append(text(xa(c["similarity"]) + 10, cy_of(3) + 4,
                      f"too different ({c['similarity']:.3f}): asked again, not reused", "note"))

    # ---- bottom panel: false hits by threshold
    tab = d["table"]
    lo, hi = tab[0]["threshold"], tab[-1]["threshold"]
    o.append(text(24, B_TOP - 44, f"False hits among the {neg['count']:,} different-question pairs, by threshold",
                  "panel"))
    o.append(text(24, B_TOP - 28, "pairs that would wrongly get another question's answer", "rowsub"))
    for n in range(0, B_YMAX + 1, 5):
        o.append(f'<line x1="{LEFT}" y1="{yb(n):.1f}" x2="{W - RIGHT}" y2="{yb(n):.1f}" class="grid"/>')
        o.append(text(LEFT - 8, yb(n) + 4, str(n), "axis", "end"))
    for r in tab[::2]:
        o.append(text(xb(r["threshold"], lo, hi), B_BOTTOM + 18, f"{r['threshold']:.2f}", "axis", "middle"))
    o.append(text(xb((lo + hi) / 2, lo, hi), B_BOTTOM + 38, "Threshold", "axis", "middle"))
    ctx = " ".join(f"{xb(r['threshold'], lo, hi):.1f},{yb(r['false_hits_without_guards']):.1f}" for r in tab)
    main = " ".join(f"{xb(r['threshold'], lo, hi):.1f},{yb(r['false_hits']):.1f}" for r in tab)
    o.append(f'<polyline points="{ctx}" class="line-ctx"/>')
    o.append(f'<polyline points="{main}" class="line-main"/>')
    for r in tab:
        o.append(f'<g><title>threshold {r["threshold"]:.2f}: {r["false_hits"]} false hits with the guards, '
                 f'{r["false_hits_without_guards"]} on similarity alone; same-meaning pairs reused '
                 f'{r["true_hits"]} of {r["positives"]}</title>'
                 f'<circle cx="{xb(r["threshold"], lo, hi):.1f}" cy="{yb(r["false_hits"]):.1f}" r="9" class="hit"/>'
                 f'<circle cx="{xb(r["threshold"], lo, hi):.1f}" cy="{yb(r["false_hits"]):.1f}" r="4" '
                 'class="dot-main"/></g>')
    first = tab[0]
    o.append(text(LEFT - 34, yb(first["false_hits_without_guards"]) - 2,
                  f"similarity only {first['false_hits_without_guards']}", "note", "end"))
    o.append(text(LEFT - 34, yb(first["false_hits"]) + 12, f"with guards {first['false_hits']}", "label", "end"))
    o.append(f'<line x1="{xb(thr, lo, hi):.1f}" y1="{B_TOP - 4}" x2="{xb(thr, lo, hi):.1f}" y2="{B_BOTTOM}" '
             'class="ref"/>')
    kept = next((r for r in tab if abs(r["threshold"] - thr) < 1e-9), None)
    if kept:
        o.append(text(xb(thr, lo, hi) - 8, B_TOP + 14,
                      f"at {thr:.2f}: {false_at} false hits; same-meaning pairs reused {kept['true_hits']} of "
                      f"{kept['positives']}", "note", "end"))

    o.append(text(24, H - 34, f"Guard pairs: {blocked} of {len(guard)} blocked by the section/number rule, "
                              f"{len(guard) - blocked - guard_reused} below the threshold, {guard_reused} reused. "
                              "Pairs written by Claude are reported apart and never counted as a hit rate.", "note"))
    o.append(text(24, H - 16, "Source: scripts/tune_semcache.py -> data/eval/semcache_threshold.json; "
                              "chart: scripts/plot_semcache.py. Hover a dot to see its pair.", "note"))
    o.append("</svg>")
    return "\n".join(o) + "\n"


def summary(d: dict) -> str:
    thr = d["chosen_threshold"]
    neg = d["negatives"]
    guard = [c for c in d.get("cases", []) if c["kind"] == "guard"]
    blocked = sum(outcome(c["similarity"], c["guards_match"], thr) == "blocked" for c in guard)
    reused = sum(outcome(c["similarity"], c["guards_match"], thr) == "reused" for c in guard)
    return (f"At threshold {thr:.2f}: {neg['count']} pairs of different evaluation questions, highest similarity "
            f"{neg['max']:.3f}, none reused. Guard pairs: {blocked} of {len(guard)} blocked by the section/number "
            f"rule, {reused} reused.")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", type=Path, default=DATA)
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()
    d = json.loads(args.data.read_text(encoding="utf-8"))
    if "negatives" not in d:
        print("Run python scripts/tune_semcache.py first (the file has no per-pair data).", file=sys.stderr)
        return 1
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(render(d), encoding="utf-8")
    print(summary(d))
    print(f"written: {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
