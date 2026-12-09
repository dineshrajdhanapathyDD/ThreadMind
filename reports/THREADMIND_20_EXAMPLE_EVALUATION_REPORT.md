# ThreadMind 20-example evaluation report (short stage)

Generated 2026-12-09. **Synthetic benchmark, 20 examples.** These are measured results on a small,
template-generated benchmark; they are not validation on real scientific research and not the final
200-example benchmark. Every ThreadMind number carries the base-model caveat in section 2.

Sources: `reports/eval/baseline_short_*`, `reports/eval/threadmind_short_*`, `reports/eval/paired_short.json`,
`reports/model_comparison_short.json` (all produced by the same `src/threadmind/evaluation/metrics.py`).

## 1. Execution details

| | Baseline | Trained adapter |
|---|---|---|
| Kaggle kernel (private, T4) | `threadmind-eval-baseline-short` v1 | `threadmind-eval-trained-short` v1 (notebook `threadmind-eval-trained-short.ipynb`) |
| When | queued 2026-12-08 ~09:36 UTC, ran while the stage was paused, COMPLETE before 2026-12-09 04:22 UTC | pushed 2026-12-09 ~04:36, COMPLETE 04:59 UTC |
| Datasets | `threadmind-eval-inputs` v2 | `threadmind-eval-inputs` v2 + `threadmind-lora-adapter-v1` v1 |
| Example IDs | TM-BENCH-0001–0004, 0041–0044, 0081–0084, 0121–0124, 0161–0164 (4 per category) | identical (checked from both meta files) |
| Benchmark | `threadmind_bench_v1.jsonl` sha256 `c8ec0b6503a46e675993769aa57579fc9683682e4d8ace572923757ae8ecc32d` | identical |
| `run_inference.py` | sha256 `ebf7c2a36e79055b20e61b114b433ca8a97af3f8ae8121872bee1d364116f670` | identical |
| Config | `config/evaluation_kaggle.yaml` (greedy, `enable_thinking=false`, max 2,048 new tokens, fp16, batch 1, seed 20261207) | identical (`config` objects equal) |
| Base model | `Qwen/Qwen3.5-4B@851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a`, `AutoModelForImageTextToText`, 1 × T4 | identical |
| Libraries | torch 2.11.0+cu130, transformers 5.27.0, accelerate 1.16.0, tokenizers 0.23.3 | identical (pinned in the trained notebook to the baseline's recorded versions); peft 0.22.0 |
| Run command | `run_inference.py --label baseline --stage short --config config/evaluation_kaggle.yaml` | same + `--label threadmind --adapter-dir <adapter>` |
| Outputs sha256 | `baseline_short_outputs.jsonl` `6611e0b85c249732a938c372215cc9762447d726317a80be5488858e6d506f59`; zip `d252936e…` | `threadmind_short_outputs.jsonl` `15b7636f4ef73bdc76e8605d0b69ee40f80e5e50c0d4f88b388ba61b8f1c977a`; `threadmind_eval_trained_short_outputs.zip` `659cb9f31df0147c269444a1b94bdc11e238f9840c9f9386890ebc3f79f445fe` (20 per-example JSON files, meta, inputs hashes, pip freeze, nvidia-smi) |
| Logs | 0 tracebacks, no upload/push operations | same |
| GPU quota used | 0.44 h (0.50 → 0.94 h) | 0.37 h (0.94 → 1.31 h) |

Quota after both runs: **1.31 h used, 28.69 h remaining** (refresh 2026-12-12). No AWS or paid resources.

## 2. Model and adapter compatibility

- Adapter `adapter_model.safetensors` sha256 `a6d98211bfbfc187353ac37c9e052391df0218f83e6a03cb82d981cc8e4cd0f7` (matches the verified upload); **128 LoRA modules injected**; no loading or compatibility errors.
- The run records: "adapter declares base 'togethercomputer/Qwen3.5-4B'; loaded on Qwen/Qwen3.5-4B@851bf6e8… (recorded alias)". Adapter metadata was not edited.
- **Unresolved risk:** `togethercomputer/Qwen3.5-4B` is not publicly readable. Architecture, tensor shapes and tokenizer vocabulary/merges match the public base, but the base weights have **not** been shown to be identical (`reports/adapter_base_compat.json`, `reports/adapter_tokenizer_vs_public_base.json`). Both runs use the public base and its tokenizer.

## 3. Baseline vs trained adapter (20 examples)

| Metric | Baseline | Trained adapter | Difference |
|---|---|---|---|
| JSON parse success (recoverable object) | 1.00 | 1.00 | 0.00 |
| Strict JSON validity (output is only JSON) | 0.90 | 1.00 | +0.10 |
| Schema validity | 0.55 | 1.00 | +0.45 |
| Relationship macro-F1 | 0.505 | 0.996 | +0.491 |
| Relationship precision (micro) | 0.446 | 0.980 | +0.534 |
| Relationship recall (micro) | 0.580 | 1.000 | +0.420 |
| Claim extraction precision / recall / F1 | 0.355 / 0.386 / 0.370 | 0.912 / 0.912 / 0.912 | +0.543 F1 |
| Evidence attribution precision | 0.597 | 0.982 | +0.386 |
| Evidence attribution recall (accuracy) | 0.632 | 0.982 | +0.351 |
| Evidence status accuracy (matched claims) | 0.611 | 0.929 | +0.318 |
| Contradiction detection F1 (per example) | 0.615 | 1.000 | +0.385 |
| Contradiction pair F1 | 0.471 | 1.000 | +0.529 |
| Unsupported claim rate (lower is better) | 0.000 | 0.018 (1 claim, TM-BENCH-0123) | +0.018 (regression) |
| Invalid (made-up) source ID rate | 0.000 | 0.000 | 0.000 |
| Overall confidence accuracy | 0.60 | 0.90 | +0.30 |
| Mean inference time per example | 72.5 s (66.9 s excl. first) | 59.4 s (53.4 s excl. first) | −13.1 s |
| Mean tokens per second | 14.5 | 10.9 | −3.6 |
| Mean output tokens | 1,005 | 603 | −402 |

Per relationship label F1 (baseline → trained): supports 0.33 → 1.00, contradicts 0.57 → 1.00, extends 1.00 → 1.00, replicates 0.59 → 1.00, critiques 0.75 → 1.00, uses_same_method 0.00 → 1.00, follow_up 0.80 → 1.00, unrelated 0.50 → 1.00, insufficient_evidence 0.00 → 0.97.

## 4. Category-level comparison (4 examples each)

| Category | Schema valid | Relationship F1 | Claim F1 | Attribution acc. | Status acc. | Confidence acc. | Contradiction FP (examples) |
|---|---|---|---|---|---|---|---|
| relationship_linking | 0.50 → 1.00 | 0.60 → 1.00 | 0.43 → 1.00 | 0.50 → 1.00 | 1.00 → 1.00 | 0.25 → 1.00 | 0 → 0 |
| claim_evidence_extraction | 0.50 → 1.00 | 0.56 → 0.93 | 0.36 → 0.86 | 0.64 → 0.91 | 0.57 → 0.90 | 0.75 → 0.75 | 1 → 0 |
| conflicting_findings | 0.50 → 1.00 | 0.48 → 1.00 | 0.33 → 0.83 | 0.67 → 1.00 | 0.50 → 0.83 | 0.50 → 1.00 | 0 → 0 (TP 4 → 4) |
| limitations_follow_up | 0.50 → 1.00 | 0.69 → 1.00 | 0.37 → 0.88 | 0.58 → 1.00 | 0.71 → 0.92 | 1.00 → 0.75 | 2 → 0 |
| missing_evidence_uncertainty | 0.75 → 1.00 | 0.10 → 1.00 | 0.35 → 1.00 | 0.75 → 1.00 | 0.44 → 1.00 | 0.50 → 1.00 | 2 → 0 |

Contradiction F1 per category is only meaningful for `conflicting_findings` (the only category whose gold has contradictions); for the others the table shows false-positive counts.

## 5. Improvements and regressions

Improvements (measured on these 20): schema validity, relationship labelling, claim extraction, attribution, evidence status and contradiction detection all rose; the baseline's main failures were writing `research_progression.step` as text (9 examples), mislabelling `insufficient_evidence` and `uses_same_method` relationships, and flagging contradictions that are not there (5 examples).

Regressions:
- One unsupported/incorrect extra claim (TM-BENCH-0123); the baseline had none.
- Confidence accuracy fell in `limitations_follow_up` (1.00 → 0.75, TM-BENCH-0123).
- Decoding speed fell from 14.5 to 10.9 tokens/s with the unmerged adapter (time per example still fell because outputs are 40% shorter).

## 6. Failure examples (trained adapter; all of its errors)

| Example | Category / variant | Error |
|---|---|---|
| TM-BENCH-0081 | conflicting_findings / failed_replication | Evidence-status swap: P001 (failed replication, critiqued by P002) marked `supported`, P003 (original study) marked `uncertain`; gold is the reverse. The `critiques P002 → P001` relationship itself is correct. Same output in the smoke and short runs (greedy decoding). |
| TM-BENCH-0044 | claim_evidence_extraction | P001 reports "2 runs" and should be `uncertain`; model said `supported`. Missed the P002 discussion claim (`insufficient`), added an extra `insufficient_evidence` relationship P001–P002, confidence `high` vs gold `moderate`. |
| TM-BENCH-0122 | limitations_follow_up / small_sample | P003 marked `uncertain`; gold `supported`. P003 states "the sample size was limited"; the gold policy keeps such claims `supported` and records the caveat as a limitation. The model's choice is defensible; this points to a gold-label policy question, not only a model error. |
| TM-BENCH-0123 | limitations_follow_up / few_runs | Added a fourth claim citing P002+P003 as `insufficient` that contradicts its own correct claims; the scorer counts it as unsupported. Confidence `low` vs gold `moderate`. |

**TM-BENCH-0081 investigation.** Records: P003 (2015, original, +13.9%), P001 (2018, "Re-running P003 … gain was not seen again"), P002 (commentary on **P001**). The model identified the critique target correctly but lowered the status of the original study instead. In the 1,020 training rows, critiques targeted the earliest experimental record in 292 of 370 cases (79%); in `conflicting_findings` it was 46 earliest vs 50 later. Training data therefore leans toward "critique lowers the original study", which is a plausible cause of this error; not proven with 1 example.

Baseline failures (for contrast): 9 examples with schema errors, relationship errors in all 20, 15 evidence-status errors, 5 contradiction false positives; details per example in `reports/eval/paired_short.json`.

## 7. Runtime comparison
| | Baseline | Trained adapter |
|---|---|---|
| Model load | ~87 s | ~87 s (plus adapter) |
| Total generation (20 examples) | 1,450 s | 1,189 s |
| Mean / median s per example | 72.5 / 63.6 | 59.4 / 54.2 |
| Mean / median tokens per second | 14.5 / 15.2 | 10.9 / 11.2 |
| Mean / max output tokens | 1,005 / 1,413 | 603 / 789 |
| Peak GPU memory | 8.78 GiB | 8.94 GiB |
| Hit 2,048-token limit | 0 | 0 |

## 8. Limitations and disclaimer
- **Synthetic benchmark.** Records and gold answers are template-generated and invented; nothing here measures performance on real scientific literature.
- The benchmark uses different topics, wording and instructions from training but the same output contract and gold-answer style, so the adapter is expected to match structure well; training eval_loss was 0.0044, consistent with close fitting of the templates.
- 20 examples (4 per category): differences are large but the sample is small; no confidence intervals; single greedy run per model.
- Baseline is evaluated zero-shot on a format it was never shown except through the prompt.
- Base-model identity caveat (section 2) applies to every trained-adapter number.
- Gold-label policy (e.g. stated caveats keep `supported`) is a design choice; TM-BENCH-0122 shows it can penalise reasonable answers.

## 9. Recommendation for the next experiment
1. Run the full 200-example benchmark for both models (estimated ~4 h baseline and ~3.3 h adapter on T4 from measured speeds; within the 28.69 h quota), with the same controls, to get per-category numbers with 40 examples each.
2. Add a small set of real-paper records (clearly labelled, e.g. OpenAlex abstracts with hand-written gold) to test transfer beyond the templates.
3. In a future training data version, balance critique targets (original vs later study) and add more 1-2-run examples, then measure whether the TM-BENCH-0081 / 0044 error types fall.
4. Ask Adaption to confirm that `togethercomputer/Qwen3.5-4B` equals `Qwen/Qwen3.5-4B` (and at which revision) before release.
5. Review the gold policy for "stated caveat" cases before the full run, without changing the frozen benchmark v1 (any change would be a new benchmark version).
