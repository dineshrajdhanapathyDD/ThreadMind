# ThreadMind evaluation report (TEMPLATE, not filled)

> Every number in this report must be copied from `reports/baseline_results.json`,
> `reports/threadmind_results.json` and `reports/model_comparison.json`, which are produced only
> by `scripts/evaluate_model.py` and `scripts/compare_baseline.py` from real model outputs.
> Leave a cell as `not run` rather than estimating it.

## 1. Models
| | Baseline | ThreadMind |
|---|---|---|
| Base model | `Qwen/Qwen3.5-4B` @ revision `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a` | same |
| Adapter | none | LoRA from AutoScientist run `dc3d7dda-b817-4464-b462-9a21514cf09d` (sha256 of `adapter_model.safetensors`: ___) |
| Training data | none | `threadmind_train_v1.jsonl`, 1,020 rows, sha256 `f499bf6e…40f4` |

## 2. Benchmark
- File `data/benchmarks/threadmind_bench_v1.jsonl`, 200 rows (40 per category), sha256 `c8ec0b65…c32d`.
- Independence (from `reports/benchmark_validation.json`): 0 shared topic keys, topics, methods, baselines, settings, extensions or transfer uses with the 70 training topics; 0 identical prompts; separate instruction templates; max record 3-gram Jaccard vs any training row ___.
- Never uploaded to Adaption; never used for generation, adaptation, expansion or training.
- Synthetic records only. Results do not show performance on real papers.
- Human review of benchmark rows: ___ / 40 planned.

## 3. Identical inference conditions
From `config/evaluation.yaml` (both runs' `*_meta.json` must contain the same `config`):
single user turn, no system prompt, `enable_thinking=false`, greedy decoding, `max_new_tokens=2048`,
batch size 1, bf16, seed 20261207. Hardware: ___. torch / transformers / peft versions: ___.

## 4. Results (stage: full, 200 examples)
| Metric | Baseline | ThreadMind | Absolute improvement | Better is |
|---|---|---|---|---|
| JSON validity (strict) | | | | higher |
| JSON validity (lenient) | | | | higher |
| Schema validity | | | | higher |
| Relationship macro-F1 | | | | higher |
| Claim extraction F1 | | | | higher |
| Evidence attribution accuracy | | | | higher |
| Evidence status accuracy (matched claims) | | | | higher |
| Contradiction detection F1 (example) | | | | higher |
| Contradiction pair F1 | | | | higher |
| Unsupported claim rate | | | | lower |
| Hallucinated ID rate | | | | lower |
| Overall confidence accuracy | | | | higher |

Absolute improvement = ThreadMind − baseline. For "lower is better" rows, a negative value is an improvement.

Per-category and per-label tables: paste from `reports/model_comparison.json` and the `by_category` /
`relationship_per_label` blocks of the results files.

## 5. Metric definitions
See the module docstring of `src/threadmind/evaluation/metrics.py`. Summary:
- Relationship items are (unordered record pair, label); macro-F1 averages the labels present in gold.
- Claim items are (set of source IDs, evidence status).
- Evidence attribution accuracy: share of gold claims whose exact source-ID set appears in the prediction.
- Unsupported claim: cites a non-supplied ID, cites nothing, contains a number not in the cited records, or contains a DOI/URL/author-style citation.
- Outputs that are not recoverable JSON count as empty predictions, not as skipped examples.

## 6. AutoScientist's own evaluation (separate from this benchmark)
`best_win_rate` ___, iterations ___, `best_hyperparams` ___ (from `reports/training_run.json`). This is the platform's head-to-head win rate on evaluations derived from the training data; it is not the held-out benchmark.

## 7. Failure cases
At least five concrete examples (example ID, what the model output, what the gold says), including any
fabricated IDs, wrong contradiction calls and causal claims from observational records.

## 8. Limitations
- Synthetic, template-generated training and benchmark data; the benchmark shares the output contract and record format with training.
- No evaluation on real research records yet.
- Single run per model (greedy), no confidence intervals unless added.
