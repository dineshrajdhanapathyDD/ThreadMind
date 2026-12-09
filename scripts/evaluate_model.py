"""Score one model's benchmark outputs (local, no model needed).

  python scripts/evaluate_model.py --label baseline --stage full
  python scripts/evaluate_model.py --label threadmind --stage full
  python scripts/evaluate_model.py --gold-sanity        # scores the gold answers against themselves

Reads reports/eval/<label>_<stage>_outputs.jsonl. Writes reports/baseline_results.json or
reports/threadmind_results.json (full stage) or reports/eval/<label>_<stage>_results.json.
Only real model outputs produce result files; there is no default or placeholder score.
"""
from __future__ import annotations

import argparse
import json
import sys

import yaml
from _common import ROOT, setup_logging, show

from threadmind.adaption_workflow import file_sha256, now
from threadmind.evaluation.metrics import gold_as_outputs, score
from threadmind.io import read_jsonl


def main() -> int:
    setup_logging()
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", choices=["baseline", "threadmind"])
    ap.add_argument("--stage", default="full", choices=["smoke", "short", "full"])
    ap.add_argument("--gold-sanity", action="store_true")
    a = ap.parse_args()
    cfg = yaml.safe_load((ROOT / "config/evaluation.yaml").read_text(encoding="utf-8"))
    bench = ROOT / cfg["benchmark"]["file"]
    if file_sha256(bench) != cfg["benchmark"]["expected_sha256"]:
        print("benchmark sha256 mismatch")
        return 2
    gold, _ = read_jsonl(bench)
    if a.gold_sanity:
        res = score(gold, gold_as_outputs(gold))
        show("gold vs gold (must be perfect)", {k: res["overall"][k] for k in (
            "json_validity_strict", "schema_validity", "relationship_macro_f1", "evidence_attribution_accuracy",
            "unsupported_claim_rate", "hallucinated_id_rate")})
        return 0
    if not a.label:
        print("--label is required")
        return 2
    out_path = ROOT / f"reports/eval/{a.label}_{a.stage}_outputs.jsonl"
    meta_path = ROOT / f"reports/eval/{a.label}_{a.stage}_meta.json"
    if not out_path.exists():
        print(f"no outputs at {out_path}; run scripts/run_inference.py first")
        return 1
    outs = {r["example_id"]: r["output"] for r in read_jsonl(out_path)[0]}
    gold = [g for g in gold if g["example_id"] in outs] if a.stage != "full" else gold
    res = {"label": a.label, "stage": a.stage, "scored_at": now(), "benchmark_sha256": cfg["benchmark"]["expected_sha256"],
           "outputs_file": str(out_path.relative_to(ROOT)), "outputs_sha256": file_sha256(out_path),
           "inference_meta": json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else None,
           **score(gold, outs)}
    dest = ROOT / (f"reports/{a.label}_results.json" if a.stage == "full" else f"reports/eval/{a.label}_{a.stage}_results.json")
    dest.write_text(json.dumps(res, indent=2, default=str), encoding="utf-8")
    show(f"{a.label} {a.stage}", {k: v for k, v in res["overall"].items() if k != "relationship_per_label"})
    return 0


if __name__ == "__main__":
    sys.exit(main())
