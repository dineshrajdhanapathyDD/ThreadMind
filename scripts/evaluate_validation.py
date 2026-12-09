"""Score models on the frozen validation set ThreadMind-Val v1 (local, no model needed).

  python scripts/evaluate_validation.py --gold-sanity                       # gold vs gold must be perfect
  python scripts/evaluate_validation.py --check-config                      # settings identical to the benchmark runs
  python scripts/evaluate_validation.py --label threadmind_v1 --outputs <file> [--stage full]
  python scripts/evaluate_validation.py --compare [--stage full]            # baseline vs v1 vs v2, overall/category/slice

Scoring uses threadmind.evaluation.metrics.score, the same function as scripts/evaluate_model.py, so
validation and benchmark numbers are computed identically. Results go to reports/validation_eval/ and
never touch reports/eval/ (benchmark v1). Refuses to score if the validation file, its manifest or the
inference settings differ from what is pinned.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml
from _common import ROOT

from threadmind.adaption_workflow import file_sha256, now
from threadmind.evaluation.metrics import gold_as_outputs, score

CFG = ROOT / "config/evaluation_validation_v1.yaml"
BENCH_CFG = ROOT / "config/evaluation_kaggle.yaml"
LABELS = ("baseline", "threadmind_v1", "threadmind_v2")
SAME_SECTIONS = ("model", "prompting", "generation", "stages")
HEADLINE = [("schema_validity",), ("json_validity_strict",), ("relationship_macro_f1",), ("claim_extraction", "f1"),
            ("evidence_attribution_accuracy",), ("evidence_status_accuracy_on_matched",),
            ("contradiction_detection_example", "f1"), ("contradiction_pairs", "f1"), ("unsupported_claim_rate",),
            ("hallucinated_id_rate",), ("overall_confidence_accuracy",)]


def load_cfg() -> dict:
    return yaml.safe_load(CFG.read_text(encoding="utf-8"))


def config_problems(cfg: dict) -> list[str]:
    bench = yaml.safe_load(BENCH_CFG.read_text(encoding="utf-8"))
    out = [f"section '{s}' differs from {BENCH_CFG.name}" for s in SAME_SECTIONS if cfg.get(s) != bench.get(s)]
    val = ROOT / cfg["benchmark"]["file"]
    man = json.loads((ROOT / cfg["benchmark"]["manifest"]).read_text(encoding="utf-8"))
    sha = file_sha256(val)
    if sha != cfg["benchmark"]["expected_sha256"]:
        out.append("validation file sha256 differs from the config")
    if sha != man["sha256"]:
        out.append("validation file sha256 differs from MANIFEST.json")
    return out


def gold_rows(cfg: dict, stage: str) -> list[dict]:
    rows = [json.loads(x) for x in (ROOT / cfg["benchmark"]["file"]).read_text(encoding="utf-8").splitlines() if x.strip()]
    n = cfg["stages"][stage]
    if n >= len(rows):
        return rows
    per, taken, out = n // 5, {}, []          # same rule as run_inference.select_stage (first n/5 per category)
    for r in rows:
        if taken.get(r["category"], 0) < per:
            out.append(r)
            taken[r["category"]] = taken.get(r["category"], 0) + 1
    return out


def get(d, path):
    for p in path:
        d = d.get(p) if isinstance(d, dict) else None
    return d


def score_slices(gold: list[dict], outs: dict[str, str], slices: list[str]) -> dict:
    res = {}
    for s in slices:
        sub = [g for g in gold if s in g.get("slices", [])]
        if sub:
            o = score(sub, {g["example_id"]: outs.get(g["example_id"], "") for g in sub})["overall"]
            res[s] = {"examples": len(sub), **{"/".join(p): get(o, p) for p in HEADLINE}}
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gold-sanity", action="store_true")
    ap.add_argument("--check-config", action="store_true")
    ap.add_argument("--compare", action="store_true")
    ap.add_argument("--label", choices=LABELS)
    ap.add_argument("--outputs", help="JSONL with example_id and output, from run_inference.py on this config")
    ap.add_argument("--stage", default="full", choices=["smoke", "short", "full"])
    a = ap.parse_args()
    cfg = load_cfg()
    problems = config_problems(cfg)
    if problems:
        print("REFUSING:", problems)
        return 2
    gold = gold_rows(cfg, a.stage)
    out_dir = ROOT / cfg["outputs_dir"]
    if a.check_config:
        print(f"config OK: {', '.join(SAME_SECTIONS)} identical to {BENCH_CFG.name}; validation sha256 matches config and manifest")
        return 0
    if a.gold_sanity:
        o = score(gold, gold_as_outputs(gold))["overall"]
        vals = {"/".join(p): get(o, p) for p in HEADLINE}
        print(json.dumps(vals, indent=1))
        perfect = all(v == (0.0 if p[0] in ("unsupported_claim_rate", "hallucinated_id_rate") else 1.0)
                      for p, v in zip(HEADLINE, vals.values()))
        print("gold sanity:", "PERFECT" if perfect else "NOT PERFECT")
        return 0 if perfect else 1
    if a.label:
        if not a.outputs:
            print("--outputs is required with --label")
            return 2
        path = Path(a.outputs)
        outs = {r["example_id"]: r["output"] for r in (json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip())}
        want = [g["example_id"] for g in gold]
        if set(outs) - set(want):
            print("REFUSING: outputs contain example IDs outside this stage of the validation set")
            return 2
        res = {"label": a.label, "stage": a.stage, "scored_at": now(), "validation_sha256": cfg["benchmark"]["expected_sha256"],
               "outputs_file": str(path), "outputs_sha256": file_sha256(path), "missing_outputs": len(set(want) - set(outs)),
               **score(gold, outs), "slices": score_slices(gold, outs, cfg["report_slices"])}
        out_dir.mkdir(parents=True, exist_ok=True)
        dest = out_dir / f"{a.label}_{a.stage}_results.json"
        dest.write_text(json.dumps(res, indent=2, default=str), encoding="utf-8")
        print(f"wrote {dest.relative_to(ROOT)}")
        return 0
    if a.compare:
        have = {lab: json.loads((out_dir / f"{lab}_{a.stage}_results.json").read_text(encoding="utf-8"))
                for lab in LABELS if (out_dir / f"{lab}_{a.stage}_results.json").exists()}
        if len(have) < 2:
            print(f"need at least two scored models in {cfg['outputs_dir']}; found {sorted(have) or 'none'} (no model has been run)")
            return 1
        if len({h["validation_sha256"] for h in have.values()}) != 1:
            print("REFUSING: results come from different validation files")
            return 2
        table = {"/".join(p): {lab: get(h["overall"], p) for lab, h in have.items()} for p in HEADLINE}
        out = {"stage": a.stage, "compared_at": now(), "models": sorted(have), "overall": table,
               "slices": {lab: h["slices"] for lab, h in have.items()},
               "note": "Synthetic validation set. Single greedy run per model. Not evidence of performance on real research."}
        dest = out_dir / f"comparison_{a.stage}.json"
        dest.write_text(json.dumps(out, indent=2), encoding="utf-8")
        print(json.dumps(table, indent=1))
        return 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
