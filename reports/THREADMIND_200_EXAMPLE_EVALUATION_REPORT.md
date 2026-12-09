# ThreadMind 200-example evaluation report

All values come from `reports/baseline_results.json`, `reports/threadmind_results.json`,
`reports/model_comparison.json` and `reports/eval/paired_full.json`. Those files were produced by
`evaluate_model.py --stage full`, `compare_baseline.py --stage full` and `paired_analysis.py --stage full`.
This is a synthetic benchmark. It is not a validation on real research literature.

## 1. Execution
| | Baseline | Trained adapter |
|---|---|---|
| Kernel | `threadmind-eval-baseline-full` | `threadmind-eval-trained-full` (COMPLETE 2026-12-09 ~15:33 UTC) |
| Datasets | eval inputs v2 | eval inputs v2 + adapter v1 |
| Example IDs | TM-BENCH-0001–0200 (40 per category) | same, 200 rows, 0 missing outputs |
| Benchmark sha256 | `c8ec0b6503a46e675993769aa57579fc9683682e4d8ace572923757ae8ecc32d` | same (checked in both meta files) |
| run_inference.py sha256 | `ebf7c2a36e79055b20e61b114b433ca8a97af3f8ae8121872bee1d364116f670` | same |
| Adapter weights sha256 | - | `a6d98211bfbfc187353ac37c9e052391df0218f83e6a03cb82d981cc8e4cd0f7` (128 LoRA modules injected) |
| Config / libraries | `config/evaluation_kaggle.yaml`, fp16, Tesla T4, torch 2.11.0+cu130, transformers 5.27.0, greedy decoding | same, plus peft 0.22.0 |
| Outputs sha256 | `b8b3d94c8c128a8d82034a39a4526c4f45de0463cd7e41fa038bab615ccf170a` | `5b5b2ebee0cbbf28d24ed3d78cce623ab62b49a4184aac5c9d0000793d423345` |
| Inference wall time (meta) | 12,277 s | 10,689 s |
| GPU hours used (Kaggle quota) | 3.46 h | about 3.0 h (quota 5.86 h → 7.78 h, of which 1.09 h was already used at 13:36 UTC) |

## 2. Adapter compatibility caveat
The adapter metadata names `togethercomputer/Qwen3.5-4B`. That repository is not public (HTTP 401). Inference loaded the adapter on
`Qwen/Qwen3.5-4B@851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a` through a recorded alias. The loader logged this in the run metadata.
The two base weights have not been proven identical. The results below are for "adapter on `Qwen/Qwen3.5-4B` at that revision".

## 3. Overall metrics (200 examples each)
| Metric | Baseline | Trained | Difference | Better is |
|---|---|---|---|---|
| JSON parse success (lenient) | 1.000 | 1.000 | 0.000 | higher |
| Strict JSON validity | 0.595 | 1.000 | +0.405 | higher |
| Schema validity | 0.380 | 0.990 | +0.610 | higher |
| Relationship macro-F1 | 0.3955 | 0.9705 | +0.575 | higher |
| Relationship micro precision / recall / F1 | 0.377 / 0.445 / 0.408 | 0.974 / 0.974 / 0.974 | +0.566 (F1) | higher |
| Claim precision / recall / F1 | 0.389 / 0.410 / 0.399 | 0.893 / 0.898 / 0.896 | +0.496 (F1) | higher |
| Evidence attribution precision / accuracy | 0.638 / 0.648 | 0.963 / 0.968 | +0.320 (accuracy) | higher |
| Evidence status accuracy (matched claims) | 0.638 | 0.928 | +0.290 | higher |
| Contradiction detection F1 (example / pair) | 0.680 / 0.538 | 0.942 / 0.925 | +0.263 / +0.387 | higher |
| Unsupported claim rate | 0.0065 | 0.0017 | -0.0048 | lower |
| Invalid (hallucinated) source ID rate | 0.0 | 0.0 | 0.0 | lower |
| Overall confidence accuracy | 0.615 | 0.935 | +0.320 | higher |
| Mean s per example / tokens per s / mean output tokens | 61.4 / 15.76 / 960.8 | 53.4 / 11.49 / 610.1 | -8.0 s | - |

Error counts from the paired analysis:
- Examples with schema errors: baseline 124, trained 2.
- Examples with relationship errors: baseline 190, trained 19.
- Evidence-status errors: baseline 143, trained 41.

## 4. Per-category results (40 examples each)
Relationship F1 is micro-F1 within the category. Contradiction F1 is "n/a" where the category has no gold or predicted contradictions.

| Category | Model | Strict JSON | Schema | Relationship F1 | Claim F1 | Attribution acc. | Status acc. | Contradiction F1 | Unsupported rate | Confidence acc. |
|---|---|---|---|---|---|---|---|---|---|---|
| claim_evidence_extraction | Baseline | 0.650 | 0.425 | 0.429 | 0.427 | 0.652 | 0.667 | n/a | 0.0 | 0.600 |
| | Trained | 1.000 | 0.975 | 0.980 | 0.965 | 0.991 | 0.974 | n/a | 0.0 | 0.950 |
| conflicting_findings | Baseline | 0.550 | 0.225 | 0.409 | 0.321 | 0.521 | 0.595 | 1.000 | 0.0083 | 0.675 |
| | Trained | 1.000 | 1.000 | 0.991 | 0.835 | 0.979 | 0.856 | 1.000 | 0.0 | 0.875 |
| limitations_follow_up | Baseline | 0.550 | 0.425 | 0.602 | 0.504 | 0.734 | 0.703 | 0.750 | 0.0077 | 0.750 |
| | Trained | 1.000 | 0.975 | 0.934 | 0.838 | 0.927 | 0.878 | 0.857 | 0.0085 | 0.925 |
| missing_evidence_uncertainty | Baseline | 0.600 | 0.375 | 0.098 | 0.357 | 0.802 | 0.461 | 0.0 (false positives only) | 0.0 | 0.550 |
| | Trained | 1.000 | 1.000 | 0.981 | 0.918 | 0.946 | 0.962 | 0.0 (1 false positive) | 0.0 | 1.000 |
| relationship_linking | Baseline | 0.625 | 0.450 | 0.456 | 0.388 | 0.542 | 0.846 | 0.0 (false positives only) | 0.0153 | 0.500 |
| | Trained | 1.000 | 1.000 | 0.979 | 0.946 | 1.000 | 1.000 | 0.0 (1 false positive) | 0.0 | 0.925 |

Relationship F1 per label (all 200 examples):

| Label | Baseline | Trained |
|---|---|---|
| supports | 0.049 | 0.976 |
| contradicts | 0.620 | 0.941 |
| extends | 0.460 | 0.991 |
| replicates | 0.388 | 0.986 |
| critiques | 0.861 | 0.993 |
| uses_same_method | 0.105 | 0.947 |
| follow_up | 0.564 | 0.933 |
| unrelated | 0.497 | 0.991 |
| insufficient_evidence | 0.016 | 0.976 |

## 5. Improvements and regressions
- **Improvements:** the trained adapter scores higher than the baseline on every aggregate metric in section 3. The unsupported claim rate is lower and the invalid ID rate is 0 for both.
- **Per category:** every category improves on strict JSON, schema validity, relationship F1, claim F1, attribution accuracy, status accuracy and confidence accuracy. The one metric that does not improve is the unsupported claim rate in `limitations_follow_up`, which stays about the same (0.0077 → 0.0085).
- **Per-example regressions:** I counted errors per example (relationship misses and extras, claim-set misses and extras, status errors, schema failure, invalid IDs, unsupported claims). Two examples have more errors with the adapter than without it:
  - TM-BENCH-0127 (limitations_follow_up / single_setting): 0 → 1. P001 marked `uncertain`; gold `supported`.
  - TM-BENCH-0155 (limitations_follow_up / single_setting): 3 → 4. P001–P002 labelled `contradicts` instead of `follow_up`, and P002 marked `uncertain` instead of `supported`.
- **Speed:** the adapter writes shorter outputs (610 vs 961 mean tokens), so each example finishes faster (53.4 vs 61.4 s), even though tokens per second are lower (11.5 vs 15.8).

## 6. Failure analysis (trained adapter)
- **Schema failures (2):** both used a relationship label outside the schema. TM-BENCH-0076 used `raises_objection` and TM-BENCH-0153 used `limitations`.
- **`follow_up` predicted as `contradicts` (5):** TM-BENCH-0129, 0146, 0153, 0155, 0157, all in `limitations_follow_up`. In each case the gold also marks the pair as a contradiction, so the model picked the contradiction label over the follow-up label.
- **Extra `insufficient_evidence` relationships (6):** TM-BENCH-0044, 0144, 0150, 0176, 0182, 0189.
- **Missed relationships in relationship_linking (5):** TM-BENCH-0007, 0014, 0021, 0029 (`replicates` predicted as `supports`), 0034.
- **Missed contradictions (3):** TM-BENCH-0128, 0131, 0138.
- **False-positive contradictions (2 examples):** TM-BENCH-0006 (3 pairs) and TM-BENCH-0198 (1 pair).
- **One unsupported claim:** TM-BENCH-0123.
- **Recurrence of the TM-BENCH-0081 error type:** the 20-example report recorded an evidence-status swap on TM-BENCH-0081. The original study was marked `uncertain` and the failed replication `supported`. At 200 examples:
  - TM-BENCH-0081 still has this swap. The output is identical to the 20-example run, as expected with greedy decoding.
  - In the `failed_replication` variant (18 examples), 12 examples have at least one gold `supported` claim predicted `uncertain`. 6 of those show the full swap seen on 0081.
  - This variant produces 18 of the 41 status errors. The baseline had status errors in 15 of the same 18 examples.
  - The earlier hypothesis was that critiques in the training data mostly target the earliest study. That still fits, but this run does not prove it.
- **Status errors by variant:**

| Variant | Status errors |
|---|---|
| failed_replication | 18 |
| small_sample | 9 |
| single_setting | 5 |
| external | 4 |
| claim_evidence_extraction / base | 3 |
| settings | 2 |

  The small_sample and single_setting errors are mostly gold `supported` predicted `uncertain`. The 20-example report noted that the gold policy keeps claims with stated caveats `supported`, so some of these are gold-policy questions rather than clear model errors.

## 7. Limitations
- The benchmark is synthetic and template-based. 37.1% of gold sentence skeletons also occur in the training data. High scores therefore partly measure how well the model learned the template format, and do not show performance on real papers.
- Each model ran once with greedy decoding. No confidence intervals or significance tests were computed.
- Base-model identity is unconfirmed (see section 2).
- The 20-example numbers in `reports/THREADMIND_20_EXAMPLE_EVALUATION_REPORT.md` are a separate, smaller stage. Do not mix them with these 200-example results.
