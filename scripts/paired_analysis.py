"""Paired baseline vs ThreadMind analysis for one stage (local). Uses the same metrics module as
evaluate_model.py. Writes reports/eval/paired_<stage>.json.

  python scripts/paired_analysis.py --stage short
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import Counter

from _common import ROOT

from threadmind.evaluation.metrics import claim_items, contradiction_pairs, parse_output, rel_items, score, unsupported_claims, referenced_ids
from threadmind.io import read_jsonl
from threadmind.schemas import schema_errors


def runtime(rows):
    s = [r["seconds"] for r in rows]
    t = [r["tokens_per_second"] for r in rows]
    o = [r["output_tokens"] for r in rows]
    return {"mean_seconds": round(statistics.mean(s), 1), "median_seconds": round(statistics.median(s), 1),
            "mean_seconds_excl_first": round(statistics.mean(s[1:]), 1),
            "mean_tokens_per_second": round(statistics.mean(t), 2), "median_tokens_per_second": round(statistics.median(t), 2),
            "mean_output_tokens": round(statistics.mean(o), 1), "max_output_tokens": max(o),
            "hit_max_tokens": sum(r["hit_max_tokens"] for r in rows),
            "peak_gpu_memory_gib_max": max(r["peak_gpu_memory_gib"] for r in rows)}


def example(g, raw):
    gold = json.loads(g["completion"])
    pred, strict = parse_output(raw)
    G, P = rel_items(gold), rel_items(pred)
    gc, pc = claim_items(gold), claim_items(pred)
    bad, n = unsupported_claims(pred, g["records"])
    sup = {r["id"] for r in g["records"]}
    ref = referenced_ids(pred)
    gstat = {frozenset(s): st for s, st in gc}
    status_swaps = [{"source_ids": sorted(s), "gold": gstat[s], "pred": st} for s, st in pc if s in gstat and gstat[s] != st]
    return {"json_strict": strict, "parsed": pred is not None,
            "schema_errors": (schema_errors(pred)[:4] if pred is not None else ["unparseable"]),
            "rel_missing": sorted([sorted(p), l] for p, l in G - P), "rel_extra": sorted([sorted(p), l] for p, l in P - G),
            "claims_gold": len(gc), "claims_pred": len(pc),
            "claim_sets_missing": sorted(sorted(s) for s, _ in gc if s not in {x for x, _ in pc}),
            "claim_sets_extra": sorted(sorted(s) for s, _ in pc if s not in {x for x, _ in gc}),
            "status_errors": status_swaps, "unsupported_claims": bad, "invalid_ids": sorted({x for x in ref if x not in sup}),
            "contradiction_gold": sorted(sorted(p) for p in contradiction_pairs(gold)),
            "contradiction_pred": sorted(sorted(p) for p in contradiction_pairs(pred)),
            "confidence": [gold["overall_confidence"], (pred or {}).get("overall_confidence")]}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="short")
    a = ap.parse_args()
    gold = {g["example_id"]: g for g in read_jsonl(ROOT / "data/benchmarks/threadmind_bench_v1.jsonl")[0]}
    runs = {lab: read_jsonl(ROOT / f"reports/eval/{lab}_{a.stage}_outputs.jsonl")[0] for lab in ("baseline", "threadmind")}
    ids = [r["example_id"] for r in runs["baseline"]]
    assert ids == [r["example_id"] for r in runs["threadmind"]]
    rows = [gold[i] for i in ids]
    out = {"stage": a.stage, "examples": len(ids), "example_ids": ids, "metrics": {}, "runtime": {}, "per_example": {}}
    for lab, rr in runs.items():
        out["metrics"][lab] = score(rows, {r["example_id"]: r["output"] for r in rr})
        out["runtime"][lab] = runtime(rr)
    for i in ids:
        g = gold[i]
        out["per_example"][i] = {"category": g["category"], "scenario_variant": g.get("scenario_variant"),
                                 **{lab: example(g, next(r["output"] for r in runs[lab] if r["example_id"] == i)) for lab in runs}}
    agg = Counter()
    for i, e in out["per_example"].items():
        for lab in ("baseline", "threadmind"):
            agg[f"{lab}_status_errors"] += len(e[lab]["status_errors"])
            agg[f"{lab}_examples_with_rel_errors"] += bool(e[lab]["rel_missing"] or e[lab]["rel_extra"])
            agg[f"{lab}_examples_with_schema_errors"] += bool(e[lab]["schema_errors"])
    out["error_counts"] = dict(agg)
    (ROOT / f"reports/eval/paired_{a.stage}.json").write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
    print(json.dumps({"error_counts": out["error_counts"], "runtime": out["runtime"]}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
