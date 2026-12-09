"""Build and validate the held-out benchmark, and prove it does not overlap training (local).

  python scripts/build_benchmark.py
Writes data/benchmarks/threadmind_bench_v1.jsonl and reports/benchmark_validation.json.
The benchmark must never be uploaded to Adaption or used for generation, adaptation or training.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter

from _common import ROOT, setup_logging, show

from threadmind.adaption_workflow import file_sha256, now
from threadmind.dataset.benchmark_topics import BENCH_TOPICS
from threadmind.dataset.generator_bench import BENCH_INSTRUCTIONS, generate_benchmark
from threadmind.dataset.generator_v2 import ALL_TOPICS, INSTRUCTIONS_V2
from threadmind.io import read_jsonl, write_jsonl
from threadmind.validation.checks import check_row, dataset_checks
from threadmind.validation.semantic import semantic_check

OUT = ROOT / "data/benchmarks/threadmind_bench_v1.jsonl"
TRAIN = ROOT / "data/training/threadmind_train_v1.jsonl"


def sh(text: str) -> set:
    w = re.findall(r"[a-z0-9]+", text.lower())
    return {tuple(w[i:i + 3]) for i in range(max(0, len(w) - 2))}


def body(p: str) -> str:
    return p.split("Research records:", 1)[-1]


def main() -> int:
    setup_logging()
    rows = generate_benchmark()
    write_jsonl(OUT, rows)
    schema_fail = {r["example_id"]: [i.code for i in check_row(r)[0] if i.level == "error"] for r in rows}
    schema_fail = {k: v for k, v in schema_fail.items() if v}
    sem_fail = {r["example_id"]: [i.code for i in semantic_check(r) if i.level == "error"] for r in rows}
    sem_fail = {k: v for k, v in sem_fail.items() if v}
    ds = [i.to_dict() for i in dataset_checks(rows)[0]]

    train, _ = read_jsonl(TRAIN)
    tt = list(ALL_TOPICS)
    fields = ("key", "topic", "method", "baseline", "setting_a", "setting_b", "extension", "other_use")
    overlap = {f: sorted({getattr(b, f) for b in BENCH_TOPICS} & {getattr(t, f) for t in tt}) for f in fields}
    train_prompts = {r["prompt"] for r in train}
    train_bodies = [sh(body(r["prompt"])) for r in train]
    nn = []
    for r in rows:
        s = sh(body(r["prompt"]))
        nn.append(max(len(s & t) / max(1, len(s | t)) for t in train_bodies))
    instr_overlap = sorted(set(BENCH_INSTRUCTIONS) & set(INSTRUCTIONS_V2))
    train_openings = {" ".join(rec["text"].split()[:4]) for r in train for rec in r["records"]}
    bench_openings = Counter(" ".join(rec["text"].split()[:4]) for r in rows for rec in r["records"])
    shared_openings = {k: v for k, v in bench_openings.items() if k in train_openings}

    report = {
        "built_at": now(), "file": str(OUT.relative_to(ROOT)), "sha256": file_sha256(OUT), "rows": len(rows),
        "category": dict(Counter(r["category"] for r in rows)), "domain": dict(Counter(r["domain"] for r in rows)),
        "scenario_variants": dict(Counter(f"{r['category']}|{r['scenario_variant']}" for r in rows)),
        "relationship_label_rows": dict(Counter(l for r in rows for l in r["relationship_labels"])),
        "evidence_status_rows": dict(Counter(s for r in rows for s in r["evidence_statuses"])),
        "rows_failing_schema_or_grounding": len(schema_fail), "rows_failing_semantic": len(sem_fail),
        "failures": {**schema_fail, **sem_fail},
        "dataset_level_issues": ds,
        "overlap_with_training": {
            "topic_fields_shared": overlap,
            "identical_prompts": sum(r["prompt"] in train_prompts for r in rows),
            "max_record_3gram_jaccard_vs_any_training_row": round(max(nn), 3),
            "mean_nearest_training_jaccard": round(sum(nn) / len(nn), 3),
            "instruction_templates_shared": instr_overlap,
            "record_openings_shared_with_training": shared_openings,
        },
        "shared_by_design": "Record header format ([Pxxx] type | year | synthetic record) and the gold completion "
                            "wording style are shared with training, since they are the input and output contract.",
        "human_review": "0 reviewed; plan: review 40 rows (8 per category) before reporting results.",
    }
    ok = (not schema_fail and not sem_fail and not any(overlap.values()) and report["overlap_with_training"]["identical_prompts"] == 0
          and not instr_overlap)
    report["independent_and_valid"] = ok
    (ROOT / "reports/benchmark_validation.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    show("benchmark", {k: v for k, v in report.items() if k != "failures"})
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
