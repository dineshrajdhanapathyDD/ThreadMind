"""Read-only pre-flight audit for the 200-example evaluation (local; no Kaggle or GPU use).

  python scripts/preflight_200.py
Writes reports/preflight_200.json. Does not modify any dataset.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import sys
from collections import Counter

from _common import ROOT, show

from threadmind.adaption_workflow import file_sha256, now
from threadmind.constants import CATEGORIES
from threadmind.dataset.benchmark_topics import BENCH_TOPICS
from threadmind.dataset.generator_v2 import ALL_TOPICS
from threadmind.io import read_jsonl
from threadmind.schemas import schema_errors

TRAIN = ROOT / "data/training/threadmind_train_v1.jsonl"
UPLOADED = ROOT / "data/training/uploaded/6e630b74-c294-474e-a5ee-6dcec19a1eb0.jsonl"
BENCH = ROOT / "data/benchmarks/threadmind_bench_v1.jsonl"
BENCH_SHA = "c8ec0b6503a46e675993769aa57579fc9683682e4d8ace572923757ae8ecc32d"


def words(t: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", t.lower())


def ngrams(t: str, k: int) -> set:
    w = words(t)
    return {tuple(w[i:i + k]) for i in range(max(0, len(w) - k + 1))}


def jac(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


def skeleton(t: str) -> str:
    """Replace numbers and record IDs, keep wording: detects shared sentence templates."""
    return re.sub(r"\bP\d{3}\b", "P#", re.sub(r"-?\d+(?:[.,]\d+)?", "N", t))


def main() -> int:
    res: dict = {"audited_at": now(), "checks": {}}
    C = res["checks"]

    def chk(name, status, detail):
        C[name] = {"status": status, "detail": detail}

    train, tperr = read_jsonl(TRAIN)
    up, _ = read_jsonl(UPLOADED)
    bench, bperr = read_jsonl(BENCH)

    # ---------------- Task 2: benchmark integrity
    sha = file_sha256(BENCH)
    ids = [r["example_id"] for r in bench]
    expected = [f"TM-BENCH-{i:04d}" for i in range(1, 201)]
    cats = Counter(r["category"] for r in bench)
    bad_gold = [r["example_id"] for r in bench if schema_errors(json.loads(r["completion"]))]
    missing_fields = [r["example_id"] for r in bench
                      if not all(r.get(k) for k in ("prompt", "completion", "records", "category", "example_id"))]
    chk("bench_hash", "PASS" if sha == BENCH_SHA else "BLOCKED", sha)
    chk("bench_200_valid_rows", "PASS" if len(bench) == 200 and not bperr else "BLOCKED",
        {"rows": len(bench), "parse_errors": len(bperr)})
    chk("bench_ids_complete_unique", "PASS" if ids == expected else "BLOCKED",
        {"duplicates": [k for k, v in Counter(ids).items() if v > 1],
         "missing": sorted(set(expected) - set(ids)), "unexpected": sorted(set(ids) - set(expected))})
    chk("bench_five_categories_40_each", "PASS" if set(cats) == set(CATEGORIES) and set(cats.values()) == {40} else "BLOCKED",
        dict(cats))
    chk("bench_reference_and_scoring_fields", "PASS" if not bad_gold and not missing_fields else "BLOCKED",
        {"gold_schema_invalid": bad_gold, "missing_fields": missing_fields})

    # ---------------- Task 1: overlap
    tp_local = {r["prompt"] for r in train}
    tp_up = {r["original_prompt"] for r in up}
    tc = {r["completion"] for r in train} | {r["original_completion"] for r in up}
    trec = {rec["text"] for r in train for rec in r["records"]}
    ttitles = {rec["title"] for r in train for rec in r["records"]}
    exact_prompt = [r["example_id"] for r in bench if r["prompt"] in tp_local or r["prompt"] in tp_up]
    exact_comp = [r["example_id"] for r in bench if r["completion"] in tc]
    exact_rec = sorted({r["example_id"] for r in bench for rec in r["records"] if rec["text"] in trec})
    shared_titles = Counter(rec["title"] for r in bench for rec in r["records"] if rec["title"] in ttitles)
    chk("exact_duplicate_prompts", "PASS" if not exact_prompt else "BLOCKED", exact_prompt)
    chk("exact_duplicate_completions", "PASS" if not exact_comp else "BLOCKED", exact_comp)
    chk("exact_duplicate_record_texts", "PASS" if not exact_rec else "BLOCKED", exact_rec)
    chk("shared_record_titles", "WARNING" if shared_titles else "PASS",
        {"distinct_titles_shared": len(shared_titles), "examples": shared_titles.most_common(5),
         "note": "Generic titles only; checked separately for topic content below."})

    tkeys = {t.key for t in ALL_TOPICS}
    fields = ("key", "topic", "method", "baseline", "setting_a", "setting_b", "extension", "other_use", "corr_x", "corr_y")
    shared = {f: sorted({getattr(b, f) for b in BENCH_TOPICS} & {getattr(t, f) for t in ALL_TOPICS}) for f in fields}
    bench_keys = Counter(r["topic_key"] for r in bench)
    chk("shared_topic_keys", "PASS" if not (set(bench_keys) & tkeys) else "BLOCKED", sorted(set(bench_keys) & tkeys))
    content_fields = ("key", "topic", "method", "baseline", "setting_a", "setting_b", "extension", "other_use")
    shared_content = {f: v for f, v in shared.items() if v and f in content_fields}
    shared_corr = {f: v for f, v in shared.items() if v and f in ("corr_x", "corr_y")}
    chk("shared_topic_content", "PASS" if not shared_content else "BLOCKED", shared_content)
    chk("shared_generic_observational_variables", "WARNING" if shared_corr else "PASS",
        {**shared_corr, "note": "Generic variable names (e.g. 'water temperature') used in correlational records."})

    id_sets = Counter(len(r["records"]) for r in bench)
    chk("shared_source_ids", "WARNING",
        {"note": "Record IDs P001-P006 are local labels reused in every example by design (both sets). They carry no content.",
         "bench_records_per_example": dict(sorted(id_sets.items()))})

    # near duplicates on record bodies (prompt after the instruction) and on completions
    def body(p):
        return p.split("Research records:", 1)[-1]
    tb = [ngrams(body(p), 3) for p in tp_up]
    tcs = [ngrams(c, 3) for c in tc]
    tc5 = [ngrams(c, 5) for c in tc]
    near_rec, near_comp, comp_nn, comp_nn5 = [], [], [], []
    for r in bench:
        s = ngrams(body(r["prompt"]), 3)
        j = max(jac(s, t) for t in tb)
        if j >= 0.5:
            near_rec.append((r["example_id"], round(j, 3)))
        c3, c5 = ngrams(r["completion"], 3), ngrams(r["completion"], 5)
        jc = max(jac(c3, t) for t in tcs)
        comp_nn.append(jc)
        comp_nn5.append(max(jac(c5, t) for t in tc5))
        if jc >= 0.8:
            near_comp.append((r["example_id"], round(jc, 3)))
    srt = sorted(comp_nn)
    chk("near_duplicate_record_bodies", "PASS" if not near_rec else "WARNING",
        {"criterion": "word 3-gram Jaccard of record section vs every uploaded training row >= 0.5",
         "count": len(near_rec), "examples": near_rec[:20]})
    chk("near_duplicate_completions", "PASS" if not near_comp else "WARNING",
        {"criterion": "word 3-gram Jaccard of gold completion vs every training completion >= 0.8",
         "count": len(near_comp), "examples": near_comp[:20],
         "nearest_3gram_jaccard": {"min": round(srt[0], 3), "median": round(srt[len(srt) // 2], 3), "max": round(srt[-1], 3)},
         "nearest_5gram_jaccard_median": round(sorted(comp_nn5)[100], 3)})

    # template-level overlap: sentence skeletons of gold explanations/claims
    def sents(comp):
        o = json.loads(comp)
        out = [c["claim"] for c in o["main_claims"]] + [x["explanation"] for x in o["relationships"]]
        out += [x["limitation"] for x in o["limitations"]] + [x["question"] for x in o["unresolved_questions"]]
        out += [x["description"] for x in o["research_progression"]]
        return out
    train_skel = {skeleton(s) for c in tc for s in sents(c)}
    bs = [s for r in bench for s in sents(r["completion"])]
    shared_sk = sum(skeleton(s) in train_skel for s in bs)
    prompt_instr = {p.split("Research records:", 1)[0] for p in tp_up}
    bench_instr = {r["prompt"].split("Research records:", 1)[0] for r in bench}
    train_rec_sk = {skeleton(rec["text"]) for r in train for rec in r["records"]}
    rec_sk = sum(skeleton(rec["text"]) in train_rec_sk for r in bench for rec in r["records"])
    n_rec = sum(len(r["records"]) for r in bench)
    chk("template_level_overlap", "WARNING",
        {"gold_sentences_with_identical_skeleton_in_training": f"{shared_sk}/{len(bs)} ({shared_sk / len(bs):.1%})",
         "record_texts_with_identical_skeleton_in_training": f"{rec_sk}/{n_rec}",
         "instruction_templates_shared": len(bench_instr & prompt_instr),
         "skeleton_rule": "numbers -> N, record IDs -> P#; other words kept",
         "interpretation": ("Gold answers use the same sentence templates as training (shared completion builder). "
                            "Record texts and instructions do not. The benchmark tests reconstruction on new topics and "
                            "wording, not free-form generalisation.")})

    # ---------------- Task 3: identical conditions (scripts/configs on disk)
    spec = importlib.util.spec_from_file_location("ri", ROOT / "scripts/run_inference.py")
    ri = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ri)
    full = ri.select_stage(bench, 200)
    chk("full_stage_selects_all_200_in_order", "PASS" if [r["example_id"] for r in full] == expected else "BLOCKED", len(full))
    res["run_inference_sha256"] = file_sha256(ROOT / "scripts/run_inference.py")
    res["metrics_sha256"] = file_sha256(ROOT / "src/threadmind/evaluation/metrics.py")
    res["bench_sha256"] = sha
    (ROOT / "reports/preflight_200.json").write_text(json.dumps(res, indent=2, default=str), encoding="utf-8")
    show("preflight", {k: v["status"] for k, v in C.items()})
    return 0


if __name__ == "__main__":
    sys.exit(main())
