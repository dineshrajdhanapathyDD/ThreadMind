"""Step 1: generate new local examples, review the adapted seed rows, and assemble training v1.

Local only. No Adaption call is made.

  python scripts/build_training_set.py [--per-category 184]

Inputs
  data/synthetic/threadmind_research_100.jsonl                 original seed (kept as-is)
  data/processed/adapted_v0.1/threadmind_adapted_v0.1.jsonl    adapted seed rows (origin adaption_adapted)
Outputs
  data/synthetic/threadmind_gen_v0.2.jsonl         all newly generated rows
  data/training/threadmind_train_v1.jsonl          final usable rows
  data/review/adapted_semantic_review.csv          per-row semantic review of the 78 adapted rows
  reports/step1_generation_report.json             counts, distributions, duplicates
Excluded by decision: all Expand rows, all Invent rows.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from itertools import combinations

from _common import ROOT, setup_logging, show

from threadmind.adaption_workflow import file_sha256, now
from threadmind.dataset.generator import generate_seed
from threadmind.dataset.generator_v2 import ALL_TOPICS, generate_v2
from threadmind.io import read_jsonl, write_jsonl
from threadmind.validation.checks import check_row
from threadmind.validation.semantic import semantic_check

SEED = ROOT / "data/synthetic/threadmind_research_100.jsonl"
ADAPTED = ROOT / "data/processed/adapted_v0.1/threadmind_adapted_v0.1.jsonl"


def shingles(text: str, k: int = 3) -> set[tuple[str, ...]]:
    import re
    w = re.findall(r"[a-z0-9]+", text.lower())
    return {tuple(w[i:i + k]) for i in range(max(0, len(w) - k + 1))}


def body(prompt: str) -> str:
    return prompt.split("Research records:", 1)[-1]


def errors(row: dict, seed_row: dict | None = None) -> tuple[list[str], list[str], list[str]]:
    schema = [f"{i.code}: {i.message}" for i in check_row(row)[0] if i.level == "error"]
    sem_all = semantic_check(row, seed_row)
    sem = [f"{i.code}: {i.message}" for i in sem_all if i.level == "error"]
    warn = [f"{i.code}: {i.message}" for i in sem_all if i.level == "warning"]
    return schema, sem, warn


def main() -> int:
    setup_logging()
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-category", type=int, default=184)
    ap.add_argument("--near-dup", type=float, default=0.85)
    a = ap.parse_args()

    seed, _ = read_jsonl(SEED)
    regen = generate_seed()
    seed_reproducible = [r["completion"] for r in regen] == [r["completion"] for r in seed] and \
                        [r["prompt"] for r in regen] == [r["prompt"] for r in seed]

    gen = generate_v2(a.per_category)
    write_jsonl(ROOT / "data/synthetic/threadmind_gen_v0.2.jsonl", gen)

    # ---- validate generated rows
    gen_schema_ok, gen_sem_ok = [], []
    gen_fail: Counter = Counter()
    for r in gen:
        s, m, _ = errors(r)
        for e in s + m:
            gen_fail[e.split(":")[0]] += 1
        if not s:
            gen_schema_ok.append(r)
            if not m:
                gen_sem_ok.append(r)

    # ---- duplicates vs seed and within generated
    seed_bodies = {body(r["prompt"]) for r in seed}
    exact_vs_seed = [r["example_id"] for r in gen_sem_ok if body(r["prompt"]) in seed_bodies]
    seen: dict[str, str] = {}
    exact_within = []
    for r in gen_sem_ok:
        b = body(r["prompt"])
        if b in seen:
            exact_within.append(r["example_id"])
        else:
            seen[b] = r["example_id"]
    drop = set(exact_vs_seed) | set(exact_within)
    cand = [r for r in gen_sem_ok if r["example_id"] not in drop]
    pool = [(r["example_id"], shingles(body(r["prompt"]))) for r in seed + cand]
    near = []
    near_drop = set()
    for (ia, sa), (ib, sb) in combinations(pool, 2):
        j = len(sa & sb) / max(1, len(sa | sb))
        if j >= a.near_dup:
            near.append({"a": ia, "b": ib, "jaccard": round(j, 3)})
            if ib.startswith("TM-G2"):
                near_drop.add(ib)
    gen_final = [r for r in cand if r["example_id"] not in near_drop]

    # ---- semantic review of adapted seed rows
    seed_by_id = {r["example_id"]: r for r in seed}
    adapted = [r for r in read_jsonl(ADAPTED)[0] if r.get("origin") == "adaption_adapted"]
    review_rows, adapted_keep = [], []
    ad_counts: Counter = Counter()
    for r in adapted:
        s, m, w = errors(r, seed_by_id.get(r["seed_example_id"]))
        verdict = "fail_schema" if s else ("fail_semantic" if m else "pass")
        ad_counts[verdict] += 1
        for e in m:
            ad_counts["sem:" + e.split(":")[0]] += 1
        if verdict == "pass":
            r2 = dict(r, example_id=f"TM-AD-{r['seed_example_id'].split('-')[-1]}", split="train")
            adapted_keep.append(r2)
        review_rows.append({"example_id": r["example_id"], "seed_example_id": r["seed_example_id"],
                            "verdict": verdict, "schema_errors": "; ".join(s)[:1500],
                            "semantic_errors": "; ".join(m)[:1500], "warnings": "; ".join(w)[:1500]})
    rp = ROOT / "data/review/adapted_semantic_review.csv"
    rp.parent.mkdir(parents=True, exist_ok=True)
    with rp.open("w", newline="", encoding="utf-8") as fh:
        wtr = csv.DictWriter(fh, fieldnames=list(review_rows[0]))
        wtr.writeheader()
        wtr.writerows(review_rows)

    # ---- seed rows through semantic checks too (should pass)
    seed_sem_fail = [r["example_id"] for r in seed if errors(r)[1]]

    final = [dict(r, origin=r.get("origin", "local_generator_v1")) for r in seed] + gen_final + adapted_keep
    ids = [r["example_id"] for r in final]
    assert len(ids) == len(set(ids)), "duplicate example ids"
    out = ROOT / "data/training/threadmind_train_v1.jsonl"
    from threadmind.dataset.guards import assert_trainable
    assert_trainable(final, "build_training_set")      # held-out validation/benchmark rows must never enter training
    write_jsonl(out, final)

    same_prompt_pairs = sum(1 for r in adapted_keep if r["prompt"] == seed_by_id[r["seed_example_id"]]["prompt"])
    report = {
        "generated_at": now(),
        "seed_regenerates_identically": seed_reproducible,
        "generator_v2": {"requested": a.per_category * 5, "generated": len(gen),
                         "pass_schema_and_grounding": len(gen_schema_ok), "pass_semantic": len(gen_sem_ok),
                         "failure_codes": gen_fail.most_common(),
                         "exact_duplicates_vs_seed": len(exact_vs_seed), "exact_duplicates_within": len(exact_within),
                         "near_duplicates_dropped": len(near_drop), "kept": len(gen_final),
                         "topics_used": len({r["topic_key"] for r in gen_final}), "topics_available": len(ALL_TOPICS),
                         "scenario_variants": dict(Counter(f"{r['category']}|{r['scenario_variant']}" for r in gen_final))},
        "near_duplicate_pairs_jaccard_ge": a.near_dup, "near_duplicate_pairs": near[:50],
        "adapted_seed_review": dict(ad_counts), "adapted_kept": len(adapted_keep),
        "adapted_kept_with_identical_prompt_to_seed": same_prompt_pairs,
        "seed_rows_failing_semantic": seed_sem_fail,
        "excluded_by_decision": {"expand_rows": 900, "invent_rows": 100},
        "final": {"file": str(out.relative_to(ROOT)), "sha256": file_sha256(out), "rows": len(final),
                  "by_origin": dict(Counter(r["origin"] for r in final)),
                  "category": dict(Counter(r["category"] for r in final)),
                  "domain": dict(Counter(r["domain"] for r in final)),
                  "relationship_label_rows": dict(Counter(l for r in final for l in r["relationship_labels"])),
                  "evidence_status_rows": dict(Counter(s for r in final for s in r["evidence_statuses"])),
                  "records_per_example": dict(sorted(Counter(len(r["records"]) for r in final).items()))},
        "autoscientist_min_sft_rows": 1000,
    }
    report["final"]["meets_autoscientist_minimum"] = report["final"]["rows"] >= 1000
    (ROOT / "reports/step1_generation_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    show("step 1 summary", {k: v for k, v in report.items() if k != "near_duplicate_pairs"})
    return 0


if __name__ == "__main__":
    sys.exit(main())
