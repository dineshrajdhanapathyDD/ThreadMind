"""Compare baseline and ThreadMind results (local).

  python scripts/compare_baseline.py [--stage full]
Needs reports/baseline_results.json and reports/threadmind_results.json produced from real outputs.
Checks both runs used the same benchmark and identical inference settings, then writes
reports/model_comparison.json and reports/model_comparison.md.
Absolute improvement = ThreadMind - baseline. For rates where lower is better (unsupported claims,
hallucinated IDs) a negative difference is an improvement; the table says so per row.
"""
from __future__ import annotations

import argparse
import json
import sys

from _common import ROOT, setup_logging

from threadmind.adaption_workflow import now

ROWS = [  # (label, path in 'overall', higher_is_better)
    ("JSON validity (strict)", ("json_validity_strict",), True),
    ("JSON validity (lenient)", ("json_validity_lenient",), True),
    ("Schema validity", ("schema_validity",), True),
    ("Relationship macro-F1", ("relationship_macro_f1",), True),
    ("Relationship micro-F1", ("relationship_micro", "f1"), True),
    ("Claim extraction F1", ("claim_extraction", "f1"), True),
    ("Evidence attribution accuracy", ("evidence_attribution_accuracy",), True),
    ("Evidence status accuracy (matched claims)", ("evidence_status_accuracy_on_matched",), True),
    ("Contradiction detection F1 (example)", ("contradiction_detection_example", "f1"), True),
    ("Contradiction pair F1", ("contradiction_pairs", "f1"), True),
    ("Unsupported claim rate", ("unsupported_claim_rate",), False),
    ("Hallucinated ID rate", ("hallucinated_id_rate",), False),
    ("Overall confidence accuracy", ("overall_confidence_accuracy",), True),
]


def get(d: dict, path: tuple) -> float | None:
    for p in path:
        if d is None:
            return None
        d = d.get(p)
    return d


def main() -> int:
    setup_logging()
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="full")
    a = ap.parse_args()
    sfx = "results.json"
    bp = ROOT / ("reports/baseline_" + sfx if a.stage == "full" else f"reports/eval/baseline_{a.stage}_{sfx}")
    tp = ROOT / ("reports/threadmind_" + sfx if a.stage == "full" else f"reports/eval/threadmind_{a.stage}_{sfx}")
    if not (bp.exists() and tp.exists()):
        print("both result files are required; nothing compared")
        return 1
    b, t = json.loads(bp.read_text()), json.loads(tp.read_text())
    problems = []
    if b["benchmark_sha256"] != t["benchmark_sha256"]:
        problems.append("different benchmark files")
    if b["overall"]["examples"] != t["overall"]["examples"]:
        problems.append("different example counts")
    bm, tm = b.get("inference_meta") or {}, t.get("inference_meta") or {}
    if bm.get("config") != tm.get("config"):
        problems.append("inference settings differ")
    if bm.get("example_ids") != tm.get("example_ids"):
        problems.append("example IDs differ between the two runs")
    if bm.get("run_inference_sha256") != tm.get("run_inference_sha256"):
        problems.append("different run_inference.py versions")
    if problems:
        print("REFUSING to compare:", problems)
        return 1
    table = []
    for name, path, hib in ROWS:
        bv, tv = get(b["overall"], path), get(t["overall"], path)
        diff = None if bv is None or tv is None else round(tv - bv, 4)
        better = None if diff is None else (diff > 0 if hib else diff < 0)
        table.append({"metric": name, "baseline": bv, "threadmind": tv, "absolute_improvement": diff,
                      "higher_is_better": hib, "threadmind_better": better})
    out = {"compared_at": now(), "stage": a.stage, "baseline_file": str(bp.relative_to(ROOT)),
           "threadmind_file": str(tp.relative_to(ROOT)), "examples": b["overall"]["examples"],
           "benchmark_sha256": b["benchmark_sha256"], "metrics": table,
           "by_category": {c: {"baseline_macro_rel_f1_micro": get(b["by_category"][c], ("relationship_micro", "f1")),
                               "threadmind_rel_f1_micro": get(t["by_category"][c], ("relationship_micro", "f1"))}
                           for c in b["by_category"]}}
    sfx_out = "" if a.stage == "full" else f"_{a.stage}"
    if a.stage != "full":
        out["label"] = f"FUNCTIONAL {a.stage.upper()} TEST ({out['examples']} examples), not final benchmark performance"
    (ROOT / f"reports/model_comparison{sfx_out}.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    md = ["| Metric | Baseline | ThreadMind | Absolute improvement | Better is |", "|---|---|---|---|---|"]
    for r in table:
        md.append(f"| {r['metric']} | {r['baseline']} | {r['threadmind']} | {r['absolute_improvement']} | "
                  f"{'higher' if r['higher_is_better'] else 'lower'} |")
    (ROOT / f"reports/model_comparison{sfx_out}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    sys.exit(main())
