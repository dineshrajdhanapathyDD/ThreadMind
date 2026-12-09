"""Downloadable documents: existing reports (read as-is) and generated cards built from the snapshot."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .paths import DOCS, REPORTS
from .snapshot import build_snapshot

# key -> (filename, title[, folder]); folder defaults to reports/
EXISTING = {
    "evaluation-200": ("THREADMIND_200_EXAMPLE_EVALUATION_REPORT.md", "200-example paired evaluation report"),
    "remaining-errors": ("THREADMIND_REMAINING_ERROR_ANALYSIS.md", "Remaining-error analysis (200-example stage)"),
    "repository-audit": ("THREADMIND_REPOSITORY_AUDIT.md", "Repository audit (post-evaluation)"),
    "evaluation-20": ("THREADMIND_20_EXAMPLE_EVALUATION_REPORT.md", "20-example paired evaluation report (historical)"),
    "preflight-200": ("THREADMIND_200_EVAL_PREFLIGHT_REPORT.md", "200-example pre-flight audit"),
    "val-dataset-card": ("THREADMIND_VAL_V1_DATASET_CARD.md", "Validation set card: ThreadMind-Val v1 (frozen)", DOCS),
    "val-independence-audit": ("THREADMIND_VAL_V1_INDEPENDENCE_AUDIT.md", "Validation set quality and independence audit"),
    "gold-label-policy": ("THREADMIND_GOLD_LABEL_POLICY.md", "Gold-label policy (unchanged for cycle 2)", DOCS),
    "enhancement-proposal": ("THREADMIND_ENHANCEMENT_PROPOSAL.md", "Targeted Adaption enhancement proposal (planned)", DOCS),
    "validation-plan": ("THREADMIND_INDEPENDENT_VALIDATION_PLAN.md", "Independent validation plan (planned)", DOCS),
    "release-checklist": ("THREADMIND_RELEASE_CHECKLIST.md", "Release checklist (nothing published)", DOCS),
    "kaggle-readiness": ("KAGGLE_READINESS_REPORT.md", "Kaggle evaluation log and readiness report"),
    "usage-log": ("USAGE_LOG.md", "Adaption usage and credit log"),
    "project-status": ("PROJECT_STATUS.md", "Project status"),
}


def _existing_path(key: str) -> Path:
    f, *rest = EXISTING[key]
    folder = rest[1] if len(rest) > 1 else REPORTS
    return folder / f


def _fmt(v: Any) -> str:
    return "n/a" if v is None else (f"{v:.3f}" if isinstance(v, float) else str(v))


def dataset_card() -> str:
    s = build_snapshot()
    t, b = s["datasets"][0], s["datasets"][1]
    cats = "\n".join(f"| {k} | {v} |" for k, v in (t["category_distribution"] or {}).items())
    doms = "\n".join(f"| {k} | {v} |" for k, v in (t["domain_distribution"] or {}).items())
    return f"""# Dataset card: ThreadMind-Train v1 (DRAFT, not published)

**Synthetic data.** {s['caveats']['synthetic']}

- File: `{t['path']}` ({t['rows']} rows), sha256 `{t['sha256']}`
- Composition: 100 original seed rows (generator v1) + 920 new rows (generator v2). No Adaption Invent/Expand/adapted rows.
- Generation: seeded Python generators in `src/threadmind/dataset/`; every claim and number is rendered from the same scenario facts as the records.
- Validation: {t['validation']['rows_with_errors']} rows with errors, {t['validation']['near_duplicates']} near-duplicates; human review {t['validation']['human_reviewed']} rows.
- Adaption: uploaded raw as dataset 6e630b74-c294-474e-a5ee-6dcec19a1eb0; download verified byte-identical.
- Held-out benchmark: `{b['path']}` ({b['rows']} rows), sha256 `{b['sha256']}`; separate topics, wording and instructions; never uploaded.
- Limitation: {s['caveats']['template']}
- Licence: not yet chosen (open decision).

| Category | Rows |
|---|---|
{cats}

| Domain | Rows |
|---|---|
{doms}
"""


def model_card() -> str:
    s = build_snapshot()
    m, ev = s["model"], s["evaluation"]
    a, hp = m["adapter"], m["training"]["best_hyperparams"] or {}
    short, full = ev["stages"]["short"], ev["stages"]["full"]
    keys = (("schema", "Schema validity"), ("json_strict", "Strict JSON validity"), ("rel_macro_f1", "Relationship macro-F1"),
            ("claim_f1", "Claim extraction F1"), ("attr_recall", "Evidence attribution accuracy"),
            ("status_acc", "Evidence status accuracy"), ("contra_f1", "Contradiction F1 (example)"),
            ("contra_pair_f1", "Contradiction F1 (pair)"), ("unsupported", "Unsupported claim rate (lower is better)"),
            ("invalid_ids", "Invalid source ID rate (lower is better)"), ("confidence", "Confidence accuracy"))

    def table(stage: dict) -> str:
        return "".join(f"| {label} | {_fmt(stage['baseline']['metrics'].get(k))} | {_fmt(stage['threadmind']['metrics'].get(k))} |\n"
                       for k, label in keys)
    full_rows = table(full) if full["paired"] else ""
    short_rows = table(short) if short["paired"] else ""
    return f"""# Model card: ThreadMind LoRA v1 (DRAFT, not published)

A PEFT LoRA adapter (not a standalone model) for scientific research knowledge reconstruction. Requires `{m['base_model']}`.

## Base model and compatibility
- Evaluated on `{m['base_model']}` @ `{m['base_revision']}` ({m['licence']}).
- **Unresolved:** {m['compatibility']['message']}

## Training
- Adaption AutoScientist run `{a['run_id']}`, {m['training']['method']}, {m['training']['steps']} steps, {m['training']['epochs']} epochs.
- LoRA r {a['r']}, alpha {a['lora_alpha']}, dropout {_fmt(a['lora_dropout'])}, modules {', '.join(a['target_modules'] or [])}.
- lr {hp.get('learning_rate')}, cosine schedule, warmup {hp.get('warmup_ratio')}, weight decay {hp.get('weight_decay')}.
- Data: ThreadMind-Train v1 (1,020 synthetic rows).
- Adapter weights sha256 `{a['weights_sha256']}`.

## Evaluation (synthetic benchmark, single greedy run per model)
200-example paired results (40 per category):

| Metric | Baseline | ThreadMind |
|---|---|---|
{full_rows if full_rows else "| 200-example results | NOT AVAILABLE | NOT AVAILABLE |\n"}
Remaining errors: see `reports/THREADMIND_REMAINING_ERROR_ANALYSIS.md` (failed-replication status attribution,
stated-caveat status, follow_up vs contradicts, 2 out-of-schema labels; 2 of 200 examples regressed).

Historical 20-example stage (4 per category; small sample, not combined with the 200-example results):

| Metric | Baseline | ThreadMind |
|---|---|---|
{short_rows}
## Limitations
- {s['caveats']['synthetic']}
- {s['caveats']['template']}
- Single greedy run per model.
"""


def reproducibility() -> str:
    s = build_snapshot()
    ds = "\n".join(f"| {d['name']} | `{d['path']}` | {d['rows']} | `{(d['sha256'] or '')[:16]}…` |" for d in s["datasets"])
    return f"""# ThreadMind reproducibility guide

| Dataset | Path | Rows | sha256 |
|---|---|---|---|
{ds}

1. Regenerate data: `python scripts/generate_dataset.py` (seed) and `python scripts/build_training_set.py` (train v1).
2. Validate: `python scripts/validate_dataset.py data/training/threadmind_train_v1.jsonl`.
3. Benchmark: `python scripts/build_benchmark.py`; overlap: `python scripts/check_bench_vs_uploaded.py`.
4. Training: `config/autoscientist_train_v1.json` (Adaption AutoScientist; requires an Adaption account and approval for credits).
5. Inference: `scripts/run_inference.py --label baseline|threadmind [--adapter-dir DIR] --stage smoke|short|full --config config/evaluation_kaggle.yaml` on a GPU (Kaggle T4 used).
6. Scoring: `scripts/evaluate_model.py`, `scripts/compare_baseline.py`, `scripts/paired_analysis.py`.

Pinned: base `{s['model']['base_model']}@{s['model']['base_revision']}`, transformers 5.27.0, peft 0.22.0, torch 2.11.0+cu130.
Caveat: {s['caveats']['identity']}
"""


GENERATED = {"dataset-card": ("dataset_card.md", "Dataset card (draft)", dataset_card),
             "model-card": ("model_card.md", "Model card (draft)", model_card),
             "reproducibility": ("reproducibility.md", "Reproducibility guide", reproducibility)}


def list_documents() -> list[dict[str, Any]]:
    out = [{"key": k, "filename": v[0], "title": v[1], "kind": "existing report" if len(v) == 2 else "project document",
            "available": _existing_path(k).exists()} for k, v in EXISTING.items()]
    out += [{"key": k, "filename": f, "title": t, "kind": "generated from verified artifacts", "available": True}
            for k, (f, t, _) in GENERATED.items()]
    return out


def get_document(key: str) -> tuple[str, str] | None:
    if key in EXISTING:
        p = _existing_path(key)
        return (p.name, p.read_text(encoding="utf-8")) if p.exists() else None
    if key in GENERATED:
        f, _, fn = GENERATED[key]
        return f, fn()
    return None
