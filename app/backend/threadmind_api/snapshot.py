"""Build the read-only project snapshot the frontend displays.

Every value comes from an existing project file. Where a value does not exist, the snapshot says so instead of filling it in.
"""
from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from typing import Any

from .paths import (CHECKPOINT, DATA, DATASET_FILES, EVAL, REPORTS, RUN_ID, read_json, read_jsonl)

BASE_MODEL = "Qwen/Qwen3.5-4B"
BASE_REVISION = "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"
ADAPTER_DECLARED_BASE = "togethercomputer/Qwen3.5-4B"
IDENTITY_CAVEAT = (
    "The adapter metadata (adapter_config.json) names togethercomputer/Qwen3.5-4B, the training provider's copy, "
    "which is not publicly readable. Inference and evaluation use Qwen/Qwen3.5-4B at revision 851bf6e8. Architecture, "
    "tensor shapes and tokenizer vocabulary match, but the base weights have NOT been shown to be identical.")
SYNTHETIC_NOTE = ("All training and benchmark records are synthetic and template-generated. They are not real "
                  "publications, and results on them are not validation on real scientific research.")
TEMPLATE_NOTE = ("Benchmark gold answers share sentence templates with training (37.1% of gold sentence skeletons occur "
                 "in training). Topics, record texts and instructions do not overlap.")


def sha256(path) -> str | None:
    """Hash of a project file. In the Lambda bundle the training-row files are left out on purpose; their hashes
    were computed at build time and are read from data/public_hashes.json instead."""
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except FileNotFoundError:
        hashes = read_json(DATA / "public_hashes.json") or {}
        try:
            return hashes.get(path.relative_to(DATA.parent).as_posix())
        except ValueError:
            return None


# ------------------------------------------------------------------ metrics
METRIC_KEYS = [
    ("json_parse", "JSON parse success", ("json_validity_lenient",), True),
    ("json_strict", "Strict JSON validity", ("json_validity_strict",), True),
    ("schema", "Schema validity", ("schema_validity",), True),
    ("rel_macro_f1", "Relationship macro-F1", ("relationship_macro_f1",), True),
    ("rel_precision", "Relationship precision", ("relationship_micro", "precision"), True),
    ("rel_recall", "Relationship recall", ("relationship_micro", "recall"), True),
    ("claim_precision", "Claim precision", ("claim_extraction", "precision"), True),
    ("claim_recall", "Claim recall", ("claim_extraction", "recall"), True),
    ("claim_f1", "Claim extraction F1", ("claim_extraction", "f1"), True),
    ("attr_precision", "Evidence attribution precision", ("evidence_attribution_precision",), True),
    ("attr_recall", "Evidence attribution recall", ("evidence_attribution_accuracy",), True),
    ("status_acc", "Evidence status accuracy (matched claims)", ("evidence_status_accuracy_on_matched",), True),
    ("contra_f1", "Contradiction detection F1", ("contradiction_detection_example", "f1"), True),
    ("contra_pair_f1", "Contradiction pair F1", ("contradiction_pairs", "f1"), True),
    ("unsupported", "Unsupported claim rate", ("unsupported_claim_rate",), False),
    ("invalid_ids", "Invalid source ID rate", ("hallucinated_id_rate",), False),
    ("confidence", "Confidence accuracy", ("overall_confidence_accuracy",), True),
]


def _get(d: Any, path: tuple[str, ...]) -> Any:
    for p in path:
        if not isinstance(d, dict):
            return None
        d = d.get(p)
    return d


def metric_row(overall: dict | None) -> dict[str, Any]:
    return {k: _get(overall, path) for k, _, path, _ in METRIC_KEYS} if overall else {}


def runtime(outputs: list[dict]) -> dict[str, Any] | None:
    if not outputs:
        return None
    secs = [o["seconds"] for o in outputs]
    tps = [o.get("tokens_per_second") for o in outputs if o.get("tokens_per_second")]
    toks = [o["output_tokens"] for o in outputs]
    return {"examples": len(outputs), "mean_seconds": round(sum(secs) / len(secs), 1),
            "mean_tokens_per_second": round(sum(tps) / len(tps), 2) if tps else None,
            "mean_output_tokens": round(sum(toks) / len(toks), 1),
            "hit_max_tokens": sum(bool(o.get("hit_max_tokens")) for o in outputs)}


def stage_results(stage: str) -> dict[str, Any]:
    out: dict[str, Any] = {"stage": stage}
    for label in ("baseline", "threadmind"):
        path = (REPORTS / f"{label}_results.json") if stage == "full" else (EVAL / f"{label}_{stage}_results.json")
        res = read_json(path)
        outs = read_jsonl(EVAL / f"{label}_{stage}_outputs.jsonl")
        meta = read_json(EVAL / f"{label}_{stage}_meta.json") or {}
        if res is None:
            out[label] = {"available": False}
            continue
        out[label] = {
            "available": True, "examples": res["overall"]["examples"], "metrics": metric_row(res["overall"]),
            "per_label_f1": {k: v["f1"] for k, v in (res["overall"].get("relationship_per_label") or {}).items()},
            "by_category": {c: metric_row(v) for c, v in res["by_category"].items()},
            "runtime": runtime(outs), "outputs_sha256": res.get("outputs_sha256"),
            "run_inference_sha256": meta.get("run_inference_sha256"), "example_ids": meta.get("example_ids"),
            "environment": {k: meta.get(k) for k in ("model_class", "model_dtype", "device", "torch", "transformers", "peft")},
        }
    out["paired"] = bool(out["baseline"].get("available") and out["threadmind"].get("available"))
    return out


# ------------------------------------------------------------------ datasets
def dataset_summaries() -> list[dict[str, Any]]:
    stats = read_json(REPORTS / "train_v1_statistics.json") or {}
    val = read_json(REPORTS / "train_v1_validation.json") or {}
    bench_val = read_json(REPORTS / "benchmark_validation.json") or {}
    up = read_json(REPORTS / "train_v1_upload_verification.json") or {}
    return [
        {"key": "train_v1", "name": "ThreadMind-Train v1", "version": "threadmind_train_v1", "rows": stats.get("rows"),
         "path": "data/training/threadmind_train_v1.jsonl", "sha256": sha256(DATASET_FILES["train_v1"]),
         "role": "training (uploaded raw to Adaption, dataset 6e630b74-c294-474e-a5ee-6dcec19a1eb0)",
         "composition": {"original local seed (generator v1)": 100, "new local rows (generator v2)": 920},
         "validation": {"rows_with_errors": val.get("rows_with_errors"), "warnings": val.get("warning_count"),
                        "near_duplicates": len(val.get("near_duplicates", [])),
                        "human_reviewed": (val.get("human_review") or {}).get("accept", 0),
                        "upload_integrity_ok": up.get("integrity_ok")},
         "category_distribution": stats.get("category_distribution"), "domain_distribution": stats.get("domain_distribution"),
         "relationship_label_distribution": stats.get("relationship_label_distribution"),
         "evidence_status_distribution": stats.get("evidence_status_distribution"),
         "distinct_topics": stats.get("distinct_topics"), "synthetic": True},
        {"key": "bench_v1", "name": "ThreadMind-Bench v1 (held out)", "version": "threadmind-bench-v1", "rows": bench_val.get("rows"),
         "path": "data/benchmarks/threadmind_bench_v1.jsonl", "sha256": sha256(DATASET_FILES["bench_v1"]),
         "role": "held-out evaluation; never uploaded to Adaption",
         "validation": {"rows_failing": bench_val.get("rows_failing_schema_or_grounding", 0) + bench_val.get("rows_failing_semantic", 0),
                        "independent_and_valid": bench_val.get("independent_and_valid")},
         "category_distribution": bench_val.get("category"), "domain_distribution": bench_val.get("domain"), "synthetic": True},
        {"key": "seed_v0_1", "name": "ThreadMind-Research-100 (seed)", "version": "threadmind-research-100-v0.1", "rows": 100,
         "path": "data/synthetic/threadmind_research_100.jsonl", "sha256": sha256(DATASET_FILES["seed_v0_1"]),
         "role": "original seed; included unchanged in train v1", "synthetic": True},
        {"key": "gen_v0_2", "name": "Generator v2 rows", "version": "threadmind-research-gen-v0.2", "rows": 920,
         "path": "data/synthetic/threadmind_gen_v0.2.jsonl", "sha256": sha256(DATASET_FILES["gen_v0_2"]),
         "role": "new local rows; included in train v1", "synthetic": True},
    ] + validation_summary()


def validation_summary() -> list[dict[str, Any]]:
    """ThreadMind-Val v1 metadata from its frozen MANIFEST.json. The rows themselves are never read or served."""
    m = read_json(DATA / "validation" / "MANIFEST.json")
    if not m:
        return []
    return [{"key": "val_v1", "name": "ThreadMind-Val v1 (frozen, independent validation)", "version": m["version"],
             "rows": m["rows"], "path": m["file"], "sha256": m["sha256"],
             "role": "independent validation set, frozen before any new training row; evaluation only. "
                     "No model has been evaluated on this set yet.",
             "category_distribution": m["category_distribution"], "slices": m["slices"], "created_at": m["created_at"],
             "validation": {"rows_failing": 0, "gates": "26/26 quality and independence gates passed"},
             "models_evaluated": [], "synthetic": True}]


def with_row_access(ds: list[dict[str, Any]]) -> list[dict[str, Any]]:
    from . import settings
    for d in ds:
        d["rows_available"] = d["key"] in DATASET_FILES and (not settings.PUBLIC or d["key"] in settings.PUBLIC_ROW_DATASETS)
    return ds


# ------------------------------------------------------------------ adaption
def adaption_section() -> dict[str, Any]:
    ledger = read_jsonl(REPORTS / "credit_ledger.jsonl")
    adapted = read_json(REPORTS / "adapted_validation.json") or {}
    breakdown = read_json(REPORTS / "adapted_breakdown.json") or {}
    inv = read_json(REPORTS / "invent_normalization.json") or {}
    q = (adapted.get("adaption_quality_evaluation") or {}).get("quality") or {}
    progress = read_jsonl(REPORTS / "training_progress.jsonl")
    run = (read_json(REPORTS / "training_run.json") or {}).get("run", {})
    step1 = read_json(REPORTS / "step1_generation_report.json") or {}
    return {
        "datasets_on_adaption": [
            {"key": "invent", "id": "629fd884-4009-479d-ac99-9abdcb91bdd5", "operation": "Invent (datasets.invent)", "rows": 100,
             "date": "2026-12-07", "credits": 10, "outcome": f"0 of 100 rows passed ThreadMind validation after normalisation "
             f"({inv.get('rejected_before_validation')} rejected before validation); excluded from training"},
            {"key": "seed", "id": "6f9295b7-6ca6-4f01-a1f2-0dcef95a583e", "operation": "Upload local seed", "rows": 100,
             "date": "2026-12-07", "credits": 0, "outcome": "uploaded; input to Adaptive Data"},
            {"key": "adapted", "id": "1a3d8b31-7809-44f8-94dc-d0ad6746fbc1", "operation": "Adaptive Data + Blueprint + Expand 900 similar rows",
             "rows": adapted.get("downloaded_rows"), "date": "2026-12-07", "credits": 10,
             "outcome": "78/100 adapted seed rows and 230/900 Expand rows passed schema checks; 31 adapted rows passed semantic "
                        "review; all excluded from training by decision"},
            {"key": "train_v1_raw", "id": "6e630b74-c294-474e-a5ee-6dcec19a1eb0", "operation": "Raw upload of threadmind_train_v1",
             "rows": 1020, "date": "2026-12-07", "credits": 0, "outcome": "verified byte-identical to local file; used for AutoScientist"},
        ],
        "adaptive_data": {
            "original_rows": 100, "expanded_rows": adapted.get("downloaded_rows"),
            "adapted_seed_pass": (breakdown.get("passing_by_origin") or {}).get("adaption_adapted"),
            "expand_pass": (breakdown.get("passing_by_origin") or {}).get("adaption_expand"),
            "adapted_semantic_pass": (step1.get("adapted_seed_review") or {}).get("pass"),
            "quality_grade_before": q.get("grade_before"), "quality_grade_after": q.get("grade_after"),
            "quality_score_before": q.get("score_before"), "quality_score_after": q.get("score_after"),
            "blueprint_file": "config/blueprint.md",
            "note": "Adaption's own quality grade fell from A to B after adaptation; ThreadMind validation rejected most rewritten rows.",
        },
        "autoscientist": {
            "run_id": run.get("id"), "model": run.get("model"), "status": run.get("status"), "created_at": run.get("created_at"),
            "completed_at": run.get("completed_at"), "iterations_completed": run.get("iterations_completed"),
            "max_iterations": run.get("max_iterations"), "best_win_rate": run.get("best_win_rate"),
            "target_win_rate": run.get("target_win_rate"), "training_method": run.get("training_method"),
            "best_hyperparams": run.get("best_hyperparams"), "column_mapping": run.get("column_mapping"),
            "voucher_note": "Voucher AdaptYourWorld; the app showed 0 credits (user-reported; the API has no voucher field).",
            "progress": [{"at": p["at"], "iterations": p["iterations_completed"], "best_win_rate": p["best_win_rate"],
                          "status": p["status"]} for p in progress],
            "win_rate_note": "AutoScientist's own head-to-head win rate on data derived from the training set; not the held-out benchmark.",
        },
        "credit_ledger": {
            "starting_balance": ledger[0]["available_credits"] if ledger else None,
            "entries": [{"at": e["at"], "label": e["label"], "balance": e["available_credits"],
                         "change": e.get("change_since_previous")} for e in ledger],
            "last_verified_balance": ledger[-1]["available_credits"] if ledger else None,
            "last_verified_at": ledger[-1]["at"] if ledger else None,
            "consumed": (ledger[0]["available_credits"] - ledger[-1]["available_credits"]) if ledger else None,
            "operations": [
                {"operation": "Invent, 100 rows", "quoted": 10, "actual": 10},
                {"operation": "Adaptive Data + Expand 900 (approved as 1-credit run)", "quoted": 1, "actual": 10,
                 "note": "9 credits over the approved amount: an earlier estimate call saved an Expand selection on the dataset. Fixed in code."},
                {"operation": "Seed upload / raw training upload", "quoted": 0, "actual": 0},
                {"operation": "AutoScientist SFT run", "quoted": None, "actual": 0, "note": "voucher; no API estimate exists"},
            ],
            "live_api": False,
            "note": "Balance read via the free Invent estimate field available_credits. The app does not call Adaption live.",
        },
    }


# ------------------------------------------------------------------ model
def model_section() -> dict[str, Any]:
    run = (read_json(REPORTS / "training_run.json") or {}).get("run", {})
    acfg = read_json(CHECKPOINT / "adapter_config.json") or {}
    ver = read_json(REPORTS / "checkpoint_verification.json") or {}
    ts = read_json(CHECKPOINT / "trainer_state.json") or {}
    tok = read_json(REPORTS / "adapter_tokenizer_vs_public_base.json") or {}
    compat = read_json(REPORTS / "adapter_base_compat.json") or {}
    hist = ts.get("log_history", [])
    return {
        "base_model": BASE_MODEL, "base_revision": BASE_REVISION, "licence": "apache-2.0 (Qwen/Qwen3.5-4B, Hugging Face metadata)",
        "adapter": {"name": "ThreadMind LoRA v1", "run_id": RUN_ID, "format": ver.get("format"),
                    "declared_base": acfg.get("base_model_name_or_path"), "peft_type": acfg.get("peft_type"),
                    "task_type": acfg.get("task_type"), "r": acfg.get("r"), "lora_alpha": acfg.get("lora_alpha"),
                    "lora_dropout": acfg.get("lora_dropout"), "target_modules": acfg.get("target_modules"),
                    "weights_sha256": (ver.get("adapter_safetensors") or {}).get("sha256"),
                    "weights_bytes": (ver.get("adapter_safetensors") or {}).get("bytes"),
                    "tensors": (ver.get("adapter_safetensors") or {}).get("tensors"),
                    "archive_sha256": ver.get("archive_sha256"), "files": ver.get("files"),
                    "kaggle_dataset": "dineshrajdhanapathy/threadmind-lora-adapter-v1 (private, v1)",
                    "lora_modules_injected_at_load": 128},
        "training": {"method": "SFT (AutoScientist, instruction)", "dataset_id": run.get("dataset_id"),
                     "best_hyperparams": run.get("best_hyperparams"), "steps": ts.get("global_step"), "epochs": ts.get("epoch"),
                     "loss_curve": [{"step": h["step"], "loss": h["loss"]} for h in hist if "loss" in h],
                     "eval_curve": [{"step": h["step"], "epoch": round(h["epoch"], 2), "eval_loss": h["eval_loss"]}
                                    for h in hist if "eval_loss" in h]},
        "compatibility": {"severity": "unresolved", "message": IDENTITY_CAVEAT,
                          "inference_model": f"{BASE_MODEL}@{BASE_REVISION}", "declared_base": ADAPTER_DECLARED_BASE,
                          "architecture_compatible": compat.get("architecture_compatible"),
                          "tokenizer_vocab_identical": (tok.get("tokenizer") or {}).get("vocab_identical"),
                          "tokenizer_merges_identical": (tok.get("tokenizer") or {}).get("merges_identical"),
                          "weights_identity_verified": False},
        "available_models": [
            {"key": "baseline", "label": f"{BASE_MODEL} (baseline)", "serving": "not served by this app",
             "recorded_outputs": True},
            {"key": "threadmind", "label": f"{BASE_MODEL} + ThreadMind LoRA v1", "serving": "not served by this app",
             "recorded_outputs": True},
        ],
    }


# ------------------------------------------------------------------ evaluation and status
def remaining_errors() -> dict[str, Any] | None:
    """Summary of reports/eval/remaining_errors_full.json (scripts/analyze_remaining_errors.py). Counts are read, not typed."""
    d = read_json(EVAL / "remaining_errors_full.json")
    if not d:
        return None
    a, b, c = d["A_failed_replication"], d["B_relationship_classification"], d["C_regressions_and_caveats"]
    oc = a["outcome_by_critique_target"]
    cav = c["caveat_not_critiqued_gold_supported"]
    fu = b["follow_up_predicted_as_contradicts"]
    fu_baseline_note = "baseline: included the gold follow_up label in all 5" if len(fu) == 5 else "see report"
    groups = [
        {"id": "A", "priority": "highest", "title": "Failed replication: evidence status assigned to the wrong study",
         "count": f"{a['examples_with_threadmind_status_errors']} of {a['benchmark_examples']} failed-replication examples "
                  f"({a['threadmind_status_errors']} status errors); {oc.get('replication|full_swap', 0)} full swaps like TM-BENCH-0081",
         "baseline": f"baseline: status errors in {a['examples_with_baseline_status_errors']} of {a['benchmark_examples']}",
         "detail": f"Critique on the replication: {oc.get('replication|full_swap', 0)} full swaps, {oc.get('replication|correct', 0)} correct. "
                   f"No critique: {oc.get('none|original_lowered', 0)} original lowered, {oc.get('none|correct', 0)} correct. "
                   f"Critique on the original: {oc.get('original|correct', 0)} correct. The output follows one shortcut "
                   f"(the original becomes uncertain) whatever the critique target.",
         "examples": [x["example_id"] for x in a["examples"] if x["threadmind_status_errors"]]},
        {"id": "C2", "priority": "high", "title": "Stated caveat (not critiqued) lowers the study to uncertain",
         "count": f"{cav['threadmind_lowered_to_uncertain']} of {cav['examples']} limitations examples",
         "baseline": f"baseline: {cav.get('baseline_lowered', 'n/a')} of the same examples",
         "detail": "Gold keeps an author-stated caveat 'supported' unless the study is critiqued or has 2 or fewer runs. "
                   "Includes both regression examples. The gold policy itself is an open question.",
         "examples": cav.get("example_ids_lowered", [])},
        {"id": "B1", "priority": "medium", "title": "follow_up labelled contradicts",
         "count": f"{len(fu)} pairs", "baseline": fu_baseline_note,
         "detail": "Follow-ups that reverse the original result. Gold uses follow_up plus a contradictions entry; "
                   "the adapter moved the conflict into the label (contradiction F1 unaffected).",
         "examples": [x["example_id"] for x in fu]},
        {"id": "B2", "priority": "medium", "title": "Relationship labels outside the schema",
         "count": f"{len(b['invalid_labels'])} outputs", "baseline": "caught by schema validation",
         "detail": "; ".join(f"{x['example_id']}: '{x['label']}'" for x in b["invalid_labels"])
                   + ". 'raises_objection' echoes the record wording 'Objection raised against'.",
         "examples": [x["example_id"] for x in b["invalid_labels"]]},
        {"id": "R", "priority": "review", "title": "Regressions vs baseline",
         "count": f"{len(c['regressions'])} of {d['examples']} examples",
         "baseline": ", ".join(f"{x['example_id']}: {x['baseline_error_score']} -> {x['threadmind_error_score']} errors"
                               for x in c["regressions"]),
         "detail": "Both are stated-caveat status errors (C2); TM-BENCH-0155 also has the follow_up/contradicts error (B1).",
         "examples": [x["example_id"] for x in c["regressions"]]},
    ]
    return {"source": "reports/eval/remaining_errors_full.json", "report": "reports/THREADMIND_REMAINING_ERROR_ANALYSIS.md",
            "generated_at": d["generated_at"], "status_errors": d["status_errors"], "groups": groups,
            "hypothesis": "Errors cluster on record wording that occurs only in the benchmark (e.g. 'Re-running P00x under its "
                          "original conditions', 'Caveat given by the authors', 'Prompted by the caveat in'). Not proven.",
            "gold_status_rule": d["gold_status_rule"]}


METHODOLOGY = {
    "benchmark": "ThreadMind-Bench v1: 200 synthetic examples, 40 per category, with topics, record wording and "
                 "instructions separate from training; never uploaded to Adaption (sha256 c8ec0b65...c32d).",
    "models": "Baseline Qwen/Qwen3.5-4B@851bf6e8 without adapter vs the same base with ThreadMind LoRA v1.",
    "inference": "Kaggle Tesla T4, fp16, greedy decoding, batch 1, max 2,048 new tokens; identical run_inference.py "
                 "(sha256 ebf7c2a3...f670) and config/evaluation_kaggle.yaml for both models.",
    "scoring": "src/threadmind/evaluation/metrics.py for both models: lenient JSON recovery, JSON Schema, relationship "
               "(pair, label) F1, claim (source set, status) F1, attribution, contradiction detection, unsupported claims.",
    "pairing": "Same 200 example IDs for both runs; per-example differences in reports/eval/paired_full.json.",
}

LIMITATIONS = [
    "Synthetic benchmark: results are not evidence of performance on real research documents.",
    "37.1% of gold sentence skeletons also occur in training, so part of the score reflects the learned output templates.",
    "One greedy run per model; no confidence intervals have been computed yet.",
    "Benchmark v1 was used to analyse the remaining errors, so it is no longer fully untouched for any future enhanced model.",
    "Base-model identity is unconfirmed (togethercomputer/Qwen3.5-4B vs Qwen/Qwen3.5-4B).",
]


def evaluation_section() -> dict[str, Any]:
    status = read_json(REPORTS / "app_status.json") or {}
    paired = read_json(EVAL / "paired_short.json") or {}
    paired_full = read_json(EVAL / "paired_full.json") or {}
    stages = {"smoke": stage_results("smoke"), "short": stage_results("short"), "full": stage_results("full")}
    return {
        "stages": stages,
        "stage_labels": {"smoke": "5 examples (functional smoke test, historical)",
                         "short": "20 examples (historical, 4 per category)",
                         "full": "200 examples (40 per category)"},
        "default_stage": "full" if stages["full"]["paired"] else "short",
        "runs": status.get("runs", []), "kaggle_quota": status.get("kaggle_gpu_quota"),
        "short_error_counts": paired.get("error_counts"),
        "full_error_counts": paired_full.get("error_counts"),
        "failure_examples": [
            {"example_id": "TM-BENCH-0081", "model": "threadmind", "summary": "Evidence-status swap: lowered the original study instead of the critiqued failed replication."},
            {"example_id": "TM-BENCH-0044", "model": "threadmind", "summary": "Missed a 2-run caveat (supported vs uncertain), missed one claim, added one relationship."},
            {"example_id": "TM-BENCH-0122", "model": "threadmind", "summary": "Marked a study with a stated small-sample caveat uncertain; gold keeps it supported (label-policy question)."},
            {"example_id": "TM-BENCH-0123", "model": "threadmind", "summary": "Added a self-contradicting extra claim (the one unsupported claim)."},
        ],
        "remaining_errors": remaining_errors(),
        "methodology": METHODOLOGY, "limitations": LIMITATIONS,
        "caveats": [IDENTITY_CAVEAT, SYNTHETIC_NOTE, TEMPLATE_NOTE,
                    "Single greedy run per model; small samples at the 5- and 20-example stages."],
    }


TIMELINE = [
    {"step": "ThreadMind dataset creation", "date": "2026-12-07", "status": "completed", "detail": "ThreadMind-Research-100 seed generated locally and validated."},
    {"step": "Adaptive Data processing", "date": "2026-12-07", "status": "completed", "detail": "Invent (100 rows) and Adaptive Data + Blueprint + Expand (1,000 rows); 20 credits; outputs excluded after validation."},
    {"step": "1,020-row dataset preparation", "date": "2026-12-07", "status": "completed", "detail": "Generator v2 added 920 rows; train v1 = 1,020 rows, 0 validation errors; raw upload verified."},
    {"step": "AutoScientist configuration", "date": "2026-12-07", "status": "completed", "detail": "Qwen/Qwen3.5-4B, SFT, explicit column mapping; free hyperparameter recommendation."},
    {"step": "LoRA model training", "date": "2026-12-07", "status": "completed", "detail": "Run dc3d7dda: submitted 17:50, succeeded 19:10 UTC; best win rate 0.6684."},
    {"step": "Adapter preparation", "date": "2026-12-07", "status": "completed", "detail": "Adapter downloaded, verified, uploaded to a private Kaggle dataset (unmodified)."},
    {"step": "Five-example smoke tests", "date": "2026-12-07 / 2026-12-08", "status": "completed", "detail": "Balanced baseline (20:11 UTC) and ThreadMind (06:24 UTC)."},
    {"step": "Twenty-example evaluation", "date": "2026-12-09", "status": "completed", "detail": "Paired baseline vs ThreadMind on 20 examples."},
    {"step": "Two-hundred-example evaluation", "date": "2026-12-09", "status": "completed", "detail": "Baseline completed 09:13 UTC; ThreadMind completed about 15:33 UTC and was scored. Report: reports/THREADMIND_200_EXAMPLE_EVALUATION_REPORT.md."},
    {"step": "Frontend demo", "date": "2026-12-09", "status": "completed", "detail": "ThreadMind Research Intelligence Platform over recorded outputs (demo mode); FastAPI backend over verified artifacts."},
    {"step": "Remaining-error analysis", "date": "2026-12-09", "status": "completed", "detail": "reports/THREADMIND_REMAINING_ERROR_ANALYSIS.md; local, no model calls."},
    {"step": "Live inference backend", "date": None, "status": "planned", "detail": "Not configured; /api/research/analyze returns 503. Needs a GPU host (cost, requires approval)."},
    {"step": "Independent validation set", "date": "2026-12-09", "status": "completed", "detail": "ThreadMind-Val v1 frozen at 17:54 UTC before any new training row: 200 rows, sha256 1be7b1a8...2307, 26/26 quality and independence gates (docs/THREADMIND_VAL_V1_DATASET_CARD.md)."},
    {"step": "Validation runs (baseline, v1, enhanced)", "date": None, "status": "planned", "detail": "Config prepared (config/evaluation_validation_v1.yaml); no model has been run on the validation set; Kaggle GPU runs require approval."},
    {"step": "Targeted Adaption enhancement", "date": None, "status": "planned", "detail": "320 targeted rows, raw upload and an AutoScientist run; credits and training require approval (docs/THREADMIND_ENHANCEMENT_PROPOSAL.md)."},
    {"step": "Open model release", "date": None, "status": "pending", "detail": "Hugging Face and Kaggle; waiting on the base-identity answer, the training-data licence and your approval (docs/THREADMIND_RELEASE_CHECKLIST.md)."},
]

MILESTONES = [
    {"label": "1,020-row training dataset", "status": "completed"},
    {"label": "Adaptive Data processing (outputs excluded after validation)", "status": "completed"},
    {"label": "AutoScientist training (run dc3d7dda)", "status": "completed"},
    {"label": "LoRA adapter prepared and verified", "status": "completed"},
    {"label": "5-example smoke tests", "status": "completed"},
    {"label": "20-example evaluation", "status": "completed"},
    {"label": "200-example paired evaluation", "status": "completed"},
    {"label": "Frontend demo (recorded outputs)", "status": "completed"},
    {"label": "Targeted Adaption enhancement", "status": "planned", "note": "credits and training require approval"},
    {"label": "Independent validation", "status": "planned", "note": "validation set frozen (200 rows); model runs require approval"},
    {"label": "Model release", "status": "pending", "note": "requires approval; base identity open"},
]


@lru_cache(maxsize=1)
def build_snapshot() -> dict[str, Any]:
    from . import settings
    ds = with_row_access(dataset_summaries())
    ev = evaluation_section()
    train = ds[0]
    return {
        "product": {"name": "ThreadMind", "title": "ThreadMind — Research Intelligence Platform",
                    "tagline": "Turning fragmented research into connected knowledge."},
        "overview": {"training_examples": train["rows"], "benchmark_examples": ds[1]["rows"],
                     "categories": len(train["category_distribution"] or {}), "domains": len(train["domain_distribution"] or {}),
                     "base_model": BASE_MODEL, "adapter": "ThreadMind LoRA v1"},
        "datasets": ds, "adaption": adaption_section(), "model": model_section(), "evaluation": ev,
        "timeline": TIMELINE, "milestones": MILESTONES, "caveats": {"identity": IDENTITY_CAVEAT, "synthetic": SYNTHETIC_NOTE, "template": TEMPLATE_NOTE},
        "inference": {"live": False, "public_demo": settings.PUBLIC,
                      "message": (settings.PUBLIC_INFERENCE_MESSAGE if settings.PUBLIC else
                                  "Live model inference is not configured. Results shown are recorded outputs from Kaggle evaluation runs.")},
    }


def demo_examples() -> list[dict[str, Any]]:
    """The 20 short-stage benchmark examples with both models' RECORDED outputs."""
    from threadmind.evaluation.metrics import parse_output

    bench = {r["example_id"]: r for r in read_jsonl(DATASET_FILES["bench_v1"])}
    outs = {lab: {o["example_id"]: o for o in read_jsonl(EVAL / f"{lab}_short_outputs.jsonl")} for lab in ("baseline", "threadmind")}
    paired = (read_json(EVAL / "paired_short.json") or {}).get("per_example", {})
    rows = []
    for eid in outs["baseline"]:
        g = bench[eid]
        item = {"example_id": eid, "category": g["category"], "domain": g["domain"], "scenario_variant": g.get("scenario_variant"),
                "prompt": g["prompt"], "records": g["records"], "outputs": {"gold": json.loads(g["completion"])},
                "recorded": {}, "analysis": paired.get(eid)}
        for lab in ("baseline", "threadmind"):
            o = outs[lab].get(eid)
            if not o:
                continue
            obj, strict = parse_output(o["output"])
            item["outputs"][lab] = obj
            item["recorded"][lab] = {"strict_json": strict, "output_tokens": o["output_tokens"], "seconds": o["seconds"],
                                     "tokens_per_second": o.get("tokens_per_second"), "raw_output": o["output"],
                                     "source": f"reports/eval/{lab}_short_outputs.jsonl (Kaggle run, recorded)"}
        rows.append(item)
    return rows
