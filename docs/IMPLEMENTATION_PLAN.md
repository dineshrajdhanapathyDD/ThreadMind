# ThreadMind Implementation Plan

Last updated 2026-12-07 18:00 UTC. Sources: `docs/ADAPTION_INTEGRATION.md`, `docs/CHALLENGE_REQUIREMENTS.md`.
**Deadline: final submission closes 17 Dec 2026, 11:59 PM.**
Approval gates: anything marked **[credits]**, **[AWS cost]** or **[public]** needs a cost/impact statement and explicit user approval.

## Completed

| Stage | Done | Evidence |
|---|---|---|
| 1 | Environment, SDK surface, challenge rules | `docs/ADAPTION_INTEGRATION.md`, `docs/CHALLENGE_REQUIREMENTS.md` |
| 2 | Package, output schema, Blueprint, validator, review queue | `src/threadmind/`, `config/blueprint.md`, `tests/` |
| 3-4 | Seed ThreadMind-Research-100 (all pass) | `data/synthetic/threadmind_research_100.jsonl` |
| 5 | Connection verified; Invent (100 rows, 10 credits, 0 usable); seed uploaded; Adaptive Data + Blueprint + Expand 900 (10 credits, 9 over the approved amount; disclosed) | `reports/USAGE_LOG.md`, `reports/invent_normalization.json`, `reports/adapted_validation.json` |
| 6 | Generator v2 (35 new topics, new scenarios); semantic validator; training v1 = 1,020 rows (100 seed + 920 new), 0 errors, 0 near-duplicates. Adaption-generated rows excluded by decision | `data/training/threadmind_train_v1.jsonl`, `reports/step1_generation_report.json`, `reports/train_v1_validation.json` |
| 6b | Raw upload of training v1 (dataset 6e630b74…), verified identical; free hyperparameter recommendation; training config prepared | `reports/train_v1_upload_verification.json`, `config/autoscientist_train_v1.json` |
| 7 (in progress) | **AutoScientist run dc3d7dda-b817-4464-b462-9a21514cf09d submitted by the user** at 17:50:57 UTC; status running | `reports/autoscientist_runs.json` |
| 8 (prepared) | Held-out benchmark v1 (200 rows, 28 separate topics, separate wording and instructions, 0 overlap); metrics; inference and comparison scripts; report template; release guide | `data/benchmarks/threadmind_bench_v1.jsonl`, `reports/benchmark_validation.json`, `src/threadmind/evaluation/metrics.py`, `scripts/run_inference.py`, `scripts/evaluate_model.py`, `scripts/compare_baseline.py`, `config/evaluation.yaml`, `docs/EVALUATION_REPORT_TEMPLATE.md`, `docs/RELEASE_GUIDE.md` |

No evaluation result exists yet. No model has been published.

## Next

### 7. Finish training (free reads only)
1. `python scripts/monitor_training.py --wait` until a terminal state.
2. If `succeeded` and `download_available`: `python scripts/download_checkpoint.py` (records file list, format, adapter config).
3. Read the balance (`scripts/credit_balance.py`) to record actual training credits.

### 7b. Visualize (web app, required by judging)
In the Adaption app, open Visualize for dataset `threadmind-train-v1` (6e630b74…). Ask about category, relationship and evidence-status balance, rows without contradictions in the conflicting-findings category, and longest prompts. Save screenshots and the linked row IDs to `docs/visualize/`.

### 8. Evaluation [AWS cost]
- Environment: SageMaker training job (as a batch job) on `ml.g6.2xlarge` (quota 1; $1.222/hr, read 2026-12-07), or a Kaggle GPU notebook as fallback. Before creating anything: CDK stack (S3 bucket, IAM role, log group), `cdk diff`, and a cost estimate including S3 and CloudWatch Logs. No endpoint.
- Order: smoke (5 examples, load test for base + adapter) → short (20) → full (200) for **both** models with `config/evaluation.yaml` unchanged.
- Score: `evaluate_model.py --label baseline|threadmind`, then `compare_baseline.py` (refuses if benchmark or settings differ).
- Human review of 40 benchmark rows before reporting.
- `cdk destroy` and confirm deletion after results are copied locally.

### 9. Release [public]
Follow `docs/RELEASE_GUIDE.md`: verify adapter config against the base model, choose the training-data licence, create private HF repo, check, then make public; Kaggle via `kagglehub.model_upload`. Adapter and (optional) merged weights labelled separately.

### 10. Docs and demo
README, architecture diagram, reproduction steps; optional demo only after a checkpoint exists.

## Decisions
1. Seed generated locally; Invent optional and its output excluded from training.
2. Base model `Qwen/Qwen3.5-4B` (platform choice, Apache-2.0).
3. Evaluation on SageMaker `ml.g6.2xlarge`; Kaggle as fallback.
4. Release adapter + merged weights pending organiser confirmation.

## Open points
- Training cost and whether a voucher was used (user, from the app).
- Training-data licence for the release.
- Whether the adapter alone satisfies "open weights".
- Model class that loads Qwen3.5-4B for text generation (resolved by the smoke stage).
