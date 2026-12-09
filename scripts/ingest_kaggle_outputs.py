"""Import a Kaggle smoke-stage output zip, keep it unchanged, and summarise it (local).

  python scripts/ingest_kaggle_outputs.py path\\to\\threadmind_eval_smoke_outputs.zip [--label baseline]

* Copies the zip to reports/eval/archive/<label>_<stage>_<timestamp>.zip (never overwritten).
* Extracts *_outputs.jsonl / *_meta.json / pip_freeze.txt / nvidia_smi.txt into reports/eval/.
* Checks the run used the pinned benchmark and evaluation_kaggle.yaml, and that it was the base model only.
* Scores with scripts/evaluate_model.py logic and writes reports/eval/<label>_smoke_summary.json with
  per-example JSON/schema/attribution findings, timing, tokens and memory.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import yaml
from _common import ROOT, show

from threadmind.adaption_workflow import file_sha256, now
from threadmind.evaluation.metrics import claim_items, parse_output, referenced_ids, score, unsupported_claims
from threadmind.io import read_jsonl
from threadmind.schemas import schema_errors

EVAL = ROOT / "reports" / "eval"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("zip", type=Path)
    ap.add_argument("--label", default="baseline", choices=["baseline", "threadmind"])
    ap.add_argument("--stage", default="smoke", choices=["smoke", "short", "full"])
    a = ap.parse_args()
    arch = EVAL / "archive"
    arch.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    kept = arch / f"{a.label}_{a.stage}_{stamp}.zip"
    shutil.copy(a.zip, kept)
    with zipfile.ZipFile(kept) as zf:
        names = zf.namelist()
        for n in names:
            base = Path(n).name
            if base.startswith(f"{a.label}_{a.stage}_") or base in ("pip_freeze.txt", "nvidia_smi.txt"):
                if not base.startswith(a.label) and any(Path(x).name == f"{a.label}_{a.stage}_{base}" for x in names):
                    continue
                target = EVAL / (base if base.startswith(a.label) else f"{a.label}_{a.stage}_{base}")
                target.write_bytes(zf.read(n))
    outs_p, meta_p = EVAL / f"{a.label}_{a.stage}_outputs.jsonl", EVAL / f"{a.label}_{a.stage}_meta.json"
    if not outs_p.exists() or not meta_p.exists():
        print(f"zip does not contain {outs_p.name} and {meta_p.name}; found {names}")
        return 1
    meta = json.loads(meta_p.read_text(encoding="utf-8"))
    ref_cfg = yaml.safe_load((ROOT / "config/evaluation_kaggle.yaml").read_text(encoding="utf-8"))
    problems = []
    if meta.get("config") != ref_cfg:
        problems.append("run config differs from config/evaluation_kaggle.yaml")
    if meta.get("benchmark_sha256") != ref_cfg["benchmark"]["expected_sha256"]:
        problems.append("benchmark sha256 differs")
    if a.label == "baseline" and meta.get("adapter_dir"):
        problems.append("baseline run used an adapter")
    if a.label == "threadmind" and not meta.get("adapter_dir"):
        problems.append("threadmind run has no adapter")
    outs, _ = read_jsonl(outs_p)
    gold = {g["example_id"]: g for g in read_jsonl(ROOT / ref_cfg["benchmark"]["file"])[0]}
    per = []
    for o in outs:
        g = gold[o["example_id"]]
        obj, strict = parse_output(o["output"])
        bad, n = unsupported_claims(obj, g["records"])
        supplied = {r["id"] for r in g["records"]}
        ref = referenced_ids(obj)
        gsets = {s for s, _ in claim_items(json.loads(g["completion"]))}
        per.append({"example_id": o["example_id"], "category": g["category"], "json_strict": strict,
                    "json_recovered": obj is not None,
                    "schema_errors": schema_errors(obj)[:5] if obj is not None else ["no JSON object recovered"],
                    "predicted_claims": n, "unsupported_claims": bad,
                    "claims_with_gold_source_set": sum(1 for s, _ in claim_items(obj) if s in gsets),
                    "ids_referenced": len(ref), "ids_not_supplied": sorted({x for x in ref if x not in supplied}),
                    "prompt_tokens": o.get("prompt_tokens"), "output_tokens": o.get("output_tokens"),
                    "seconds": o.get("seconds"), "tokens_per_second": o.get("tokens_per_second"),
                    "peak_gpu_memory_gib": o.get("peak_gpu_memory_gib"), "hit_max_tokens": o.get("hit_max_tokens"),
                    "output_preview": o["output"][:600]})
    scored = score([gold[o["example_id"]] for o in outs], {o["example_id"]: o["output"] for o in outs})
    summary = {"ingested_at": now(), "label": a.label, "stage": a.stage, "archived_zip": str(kept.relative_to(ROOT)),
               "archived_zip_sha256": file_sha256(kept), "outputs_sha256": file_sha256(outs_p), "problems": problems,
               "environment": {k: meta.get(k) for k in ("model_class", "model_dtype", "gpu", "device", "load_seconds",
                                                        "gpu_memory_after_load_gib", "seconds_total", "torch",
                                                        "transformers", "peft", "model_load_fallback_errors")},
               "per_example": per, "metrics": scored["overall"],
               "note": "Smoke stage = 5 examples; metrics are a functional check, not a result to report."}
    (EVAL / f"{a.label}_{a.stage}_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    show(f"{a.label} {a.stage}", {k: v for k, v in summary.items() if k not in ("per_example", "metrics")})
    show("per example", [{k: v for k, v in p.items() if k != "output_preview"} for p in per])
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
