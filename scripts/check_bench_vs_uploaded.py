"""Overlap check of the benchmark against the exact rows Adaption trained on (local).

Uses the raw-mode download data/training/uploaded/<dataset_id>.jsonl (original_prompt /
original_completion), i.e. what AutoScientist received, not only the local copy.
Writes reports/benchmark_overlap_vs_uploaded.json.
"""
from __future__ import annotations

import json
import re
import sys

from _common import ROOT, show

from threadmind.adaption_workflow import file_sha256, now
from threadmind.dataset.benchmark_topics import BENCH_TOPICS
from threadmind.dataset.generator_v2 import ALL_TOPICS
from threadmind.io import read_jsonl


def sh(t: str) -> set:
    w = re.findall(r"[a-z0-9]+", t.lower())
    return {tuple(w[i:i + 3]) for i in range(max(0, len(w) - 2))}


def main() -> int:
    up = next((ROOT / "data/training/uploaded").glob("*.jsonl"))
    train, _ = read_jsonl(up)
    bench, _ = read_jsonl(ROOT / "data/benchmarks/threadmind_bench_v1.jsonl")
    tp = [r["original_prompt"] for r in train]
    tc = {r["original_completion"] for r in train}
    train_text = "\n".join(tp).lower()
    bench_text = "\n".join(r["prompt"] for r in bench).lower()
    bench_terms = {f: getattr(b, f) for b in BENCH_TOPICS for f in ("topic", "method", "setting_a", "setting_b")}
    leaked_bench_terms = sorted({getattr(b, f) for b in BENCH_TOPICS for f in ("topic", "method", "setting_a", "setting_b")
                                 if getattr(b, f).lower() in train_text})
    leaked_train_terms = sorted({getattr(t, f) for t in ALL_TOPICS for f in ("topic", "method", "setting_a", "setting_b")
                                 if getattr(t, f).lower() in bench_text})
    tsh = [sh(p.split("Research records:", 1)[-1]) for p in tp]
    worst = 0.0
    for r in bench:
        s = sh(r["prompt"].split("Research records:", 1)[-1])
        worst = max(worst, max(len(s & t) / max(1, len(s | t)) for t in tsh))
    out = {"checked_at": now(), "uploaded_file": str(up.relative_to(ROOT)), "uploaded_sha256": file_sha256(up),
           "training_rows": len(train), "benchmark_rows": len(bench),
           "identical_prompts": sum(r["prompt"] in set(tp) for r in bench),
           "identical_completions": sum(r["completion"] in tc for r in bench),
           "benchmark_topic_terms_found_in_training_text": leaked_bench_terms,
           "training_topic_terms_found_in_benchmark_text": leaked_train_terms,
           "max_record_3gram_jaccard": round(worst, 3)}
    out["no_overlap"] = (not out["identical_prompts"] and not out["identical_completions"]
                         and not leaked_bench_terms and not leaked_train_terms)
    (ROOT / "reports/benchmark_overlap_vs_uploaded.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    show("benchmark vs uploaded training data", out)
    return 0 if out["no_overlap"] else 1


if __name__ == "__main__":
    sys.exit(main())
