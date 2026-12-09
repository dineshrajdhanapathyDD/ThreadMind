# ThreadMind Project Status

Updated 2026-12-07 18:00 UTC. Final submission closes **17 Dec 2026, 11:59 PM**.

## Challenge checklist

| Requirement | Status |
|---|---|
| Training dataset | Done: threadmind_train_v1, 1,020 rows, all checks pass. Human review 0/1,020. |
| Adaptive Data + Blueprint, Expand, Invent | Used (20 credits). Outputs excluded from training after validation. |
| AutoScientist | **Succeeded** 19:10 UTC: run `dc3d7dda-b817-4464-b462-9a21514cf09d`, 3/3 iterations, best_win_rate 0.6684 (platform metric, target 0.7). Voucher `AdaptYourWorld`, 0 credits. |
| Checkpoint | **Downloaded and statically verified**: LoRA adapter r32/α64 (sha256 `a6d98211…`), archive sha256 `33f203a6…`. Warning: adapter declares base `togethercomputer/Qwen3.5-4B`; architecture matches public `Qwen/Qwen3.5-4B`, weight identity unproven. See `reports/KAGGLE_READINESS_REPORT.md`. |
| Kaggle | Private datasets `threadmind-eval-inputs` (v2, balanced sampling) and `threadmind-lora-adapter-v1` (hash-verified, unmodified). **Balanced baseline smoke done** (5/5 outputs, 1 per category). ThreadMind smoke done (same 5 IDs, script, config; 128 LoRA modules injected); functional smoke comparison in `reports/model_comparison_smoke.json`. GPU 0.50 h used, 29.50 h left. Open risk: adapter base `togethercomputer/Qwen3.5-4B` vs public `Qwen/Qwen3.5-4B` (weights unverified). See `reports/KAGGLE_READINESS_REPORT.md` §8. |
| Visualize | Not started (web app). |
| Held-out benchmark | Built: 200 rows, 40 per category, 0 topic/instruction overlap with training, all checks pass. Human review 0/40. |
| Baseline vs ThreadMind | **20-example stage done** (synthetic, 4 per category, identical IDs/script/config): e.g. schema validity 0.55 → 1.00, relationship macro-F1 0.505 → 0.996, claim F1 0.370 → 0.912, unsupported claims 0 → 1 of 57. Report: `reports/THREADMIND_20_EXAMPLE_EVALUATION_REPORT.md`. Full 200 not run; pre-flight audit done (`reports/THREADMIND_200_EVAL_PREFLIGHT_REPORT.md`), both full notebooks staged, not submitted. Base-model identity caveat applies. GPU 1.31 h used, 28.69 h left. |
| Checkpoint | Not available yet. |
| Model card, HF + Kaggle release | Guide prepared (`docs/RELEASE_GUIDE.md`); nothing published. |

## Datasets and runs on Adaption
| Key | Id | Notes |
|---|---|---|
| invent | 629fd884-4009-479d-ac99-9abdcb91bdd5 | 100 rows |
| seed | 6f9295b7-6ca6-4f01-a1f2-0dcef95a583e | 100 rows |
| adapted | 1a3d8b31-7809-44f8-94dc-d0ad6746fbc1 | 1,000 rows |
| train_v1_raw | 6e630b74-c294-474e-a5ee-6dcec19a1eb0 | 1,020 rows, verified identical |
| run threadmind-sft | dc3d7dda-b817-4464-b462-9a21514cf09d | running |

## Credits (Adaption actual)
1550 → 1530 (Invent 10, Adapt+Expand 10). Balance read after training submission: 1530 (no change yet; training charges may appear later). Training cost and voucher: to be supplied by the user. Log: `reports/USAGE_LOG.md`.

## Release gate (all required before any publication)
1. Run `succeeded`, `download_available`, archive downloaded with sha256.
2. `reports/checkpoint_verification.json`: `passes_static_checks` true.
3. Smoke stage: adapter loads on the pinned base and generates.
4. Full benchmark for baseline and ThreadMind with identical settings; `model_comparison.json` produced.
5. User approval.

## Pre-evaluation checks (2026-12-07 18:36 UTC)
| Check | Result |
|---|---|
| 1. Final training status / run ID | **Pending**: run dc3d7dda… still running (1/3, best_win_rate 0.5053 at 18:29). Monitor running. |
| 2. Adapter download + SHA-256 | Pending (automatic on success; `reports/checkpoint_verification.json`) |
| 3. Adapter loads on Qwen/Qwen3.5-4B and generates | Pending: needs a GPU (smoke stage). `run_inference.py` now refuses an adapter whose `base_model_name_or_path` is not `Qwen/Qwen3.5-4B` or that injects no LoRA modules |
| 4. Benchmark vs training overlap | **Pass**, checked against the exact rows Adaption received (`reports/benchmark_overlap_vs_uploaded.json`): 0 identical prompts, 0 identical completions, 0 topic/method/setting terms shared either way, max 3-gram Jaccard 0.105 |
| 5-7. Smoke → short → full, identical settings | Not started; awaiting GPU choice |

**Chosen for the smoke stage: Kaggle free GPU (T4, fp16 config).** Bundle `kaggle/threadmind-eval-inputs.zip` (benchmark, `evaluation_kaggle.yaml`, `run_inference.py`, manifest; adapter added once downloaded) and notebook `kaggle/threadmind_eval_smoke.ipynb`, built by `scripts/build_kaggle_bundle.py`. Both git-ignored except the notebook.

Compute options and costs: `docs/EVALUATION_COMPUTE_PLAN.md` (AWS estimate $5.50-$16.60, capped worst case ≈ $27; Kaggle free, unverified limits).

## Evaluation readiness
- Benchmark: `data/benchmarks/threadmind_bench_v1.jsonl` (sha256 c8ec0b65…), report `reports/benchmark_validation.json`.
- Settings: `config/evaluation.yaml` (greedy, thinking off, 2,048 new tokens, pinned base revision).
- Metric sanity: gold answers score 1.0 / 0.0 as expected; tests 46 passed.
- Needs a GPU environment (AWS approval pending) and the checkpoint.

## Post-evaluation cycle (2026-12-09)
| Item | Status |
|---|---|
| 200-example paired evaluation | completed (`reports/THREADMIND_200_EXAMPLE_EVALUATION_REPORT.md`) |
| Repository audit | completed (`reports/THREADMIND_REPOSITORY_AUDIT.md`) |
| Remaining-error analysis | completed (`reports/THREADMIND_REMAINING_ERROR_ANALYSIS.md`, `scripts/analyze_remaining_errors.py`) |
| App: 200-example Evaluation Center, milestones, reports | completed |
| Enhancement proposal | completed as a proposal; nothing generated or trained (`docs/THREADMIND_ENHANCEMENT_PROPOSAL.md`) |
| Independent validation set ThreadMind-Val v1 | completed: built and frozen 2026-12-09 17:54 UTC, 200 rows, sha256 `1be7b1a8eb4f5f2b9e0955eedf8471c41151331f36b3f7b06776be83109a2307`, 26/26 gates (`docs/THREADMIND_VAL_V1_DATASET_CARD.md`, `reports/THREADMIND_VAL_V1_INDEPENDENCE_AUDIT.md`) |
| Gold-label policy | decided: unchanged for cycle 2 (`docs/THREADMIND_GOLD_LABEL_POLICY.md`) |
| Held-out guard in training/upload scripts | completed (`src/threadmind/dataset/guards.py`) |
| Three-model validation evaluation config | prepared (`config/evaluation_validation_v1.yaml`, `scripts/evaluate_validation.py`); no model run |
| Targeted training rows (generator_v3_targeted) | planned; not started |
| Train v2 upload, AutoScientist run, new Kaggle evaluations | require approval |
| Release (Hugging Face, Kaggle) | pending: base identity, data licence, approval (`docs/THREADMIND_RELEASE_CHECKLIST.md`) |
