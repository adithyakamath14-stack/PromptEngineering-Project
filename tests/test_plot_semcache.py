"""The semantic cache validation chart (scripts/plot_semcache.py): no model, no Gemini."""
import importlib.util
import json
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("plot_semcache", ROOT / "scripts" / "plot_semcache.py")
plot = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(plot)
SVG = "{http://www.w3.org/2000/svg}"


def data():
    table = [{"threshold": t, "false_hits": f, "false_hits_without_guards": g, "true_hits": 1, "positives": 1}
             for t, f, g in [(0.80, 3, 4), (0.86, 1, 1), (0.92, 0, 0), (0.98, 0, 0)]]
    return {
        "chosen_threshold": 0.92, "table": table,
        "positives": [{"qid": "Q38~Q66", "source": "SAME_INTENT", "similarity": 0.96, "guards_match": True}],
        "negatives": {"count": 10, "max": 0.89, "near_from": 0.70, "below_near": 8,
                      "near": [{"a": "Q36", "b": "Q77", "similarity": 0.89, "guards_match": True},
                               {"a": "Q01", "b": "Q02", "similarity": 0.71, "guards_match": True}]},
        "cases": [
            {"kind": "guard", "question_a": "Section 3(p)?", "question_b": "Section 3(j)?", "similarity": 0.957,
             "guards_match": False},
            {"kind": "guard", "question_a": "First Schedule?", "question_b": "Second Schedule?", "similarity": 0.905,
             "guards_match": True},
            {"kind": "demo", "question_a": "a & b", "question_b": "a <and> b", "similarity": 0.99,
             "guards_match": True},
        ],
    }


def test_outcome_follows_the_cache_rules():
    assert plot.outcome(0.95, True, 0.92) == "reused"
    assert plot.outcome(0.95, False, 0.92) == "blocked"
    assert plot.outcome(0.91, True, 0.92) == "miss"
    assert plot.outcome(0.92, True, 0.92) == "reused"          # the threshold itself counts, as in the cache


def test_svg_is_valid_and_carries_every_pair():
    root = ET.fromstring(plot.render(data()))
    tips = [t.text for t in root.iter(f"{SVG}title")]
    assert any("Q36 / Q77: 0.890" in t for t in tips)
    assert any("Section 3(p)? | Section 3(j)?: 0.957, not reused: a section" in t for t in tips)
    assert any("a & b | a <and> b: 0.990, reused" in t for t in tips)    # escaped, not broken XML
    shapes = {el.get("class") for el in root.iter() if el.get("class", "").startswith("mark ")}
    assert shapes == {"mark miss", "mark blocked", "mark reused"}


def test_summary_counts_guard_pairs():
    s = plot.summary(data())
    assert "10 pairs of different evaluation questions, highest similarity 0.890, none reused" in s
    assert "1 of 2 blocked by the section/number rule, 0 reused" in s


def test_spread_separates_close_dots_only():
    assert plot.spread([10.0, 100.0]) == [0.0, 0.0]
    assert plot.spread([10.0, 14.0, 18.0]) == [0.0, 7.0, -7.0]
    assert plot.spread([10.0, 11.0, 12.0, 13.0]) == [0.0, 7.0, -7.0, 14.0]


def test_main_refuses_old_file_and_writes_new_one(tmp_path, monkeypatch):
    old = tmp_path / "old.json"
    old.write_text(json.dumps({"table": []}), encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["plot_semcache.py", "--data", str(old), "--out", str(tmp_path / "x.svg")])
    assert plot.main() == 1
    assert not (tmp_path / "x.svg").exists()
    new = tmp_path / "new.json"
    new.write_text(json.dumps(data()), encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["plot_semcache.py", "--data", str(new), "--out", str(tmp_path / "y.svg")])
    assert plot.main() == 0
    ET.parse(tmp_path / "y.svg")


def test_committed_data_has_no_false_hit_at_the_chosen_threshold():
    d = json.loads((ROOT / "data" / "eval" / "semcache_threshold.json").read_text(encoding="utf-8"))
    row = next(r for r in d["table"] if abs(r["threshold"] - d["chosen_threshold"]) < 1e-9)
    assert row["false_hits"] == 0
    assert all(not (c["kind"] == "guard" and c["reused"]) for c in d["cases"])
