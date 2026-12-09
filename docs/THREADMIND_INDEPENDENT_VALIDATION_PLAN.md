# ThreadMind independent validation plan

**Status (2026-12-09):** the validation set is **built and frozen**, before any new training row exists.
- File: `data/validation/threadmind_val_v1.jsonl`, sha256 `1be7b1a8…2307`, 200 rows.
- Card: `docs/THREADMIND_VAL_V1_DATASET_CARD.md`. Audit: `reports/THREADMIND_VAL_V1_INDEPENDENCE_AUDIT.md`.
- Evaluation config is prepared (`config/evaluation_validation_v1.yaml`, `scripts/evaluate_validation.py`).
- **No model has been run on it.** Kaggle runs require approval.

The plan below is kept as written. Section 2 is now implemented, with these differences:
- 21 new topics, not 28.
- Targeted slice sizes are listed in the dataset card. All minimums were met.

## 1. Why a new set is needed
- Benchmark v1 (`data/benchmarks/threadmind_bench_v1.jsonl`, sha256 `c8ec0b65…c32d`) was used to find the error patterns that the enhancement proposal targets. For an enhanced model it is therefore a development set, not an untouched test.
- Benchmark v1 stays **frozen and unchanged**. It is never used for training, generation, adaptation or prompt design, and it keeps its role as the cycle-1 comparison set.

## 2. ThreadMind-Val v1 (to build)
| Property | Plan |
|---|---|
| File | `data/validation/threadmind_val_v1.jsonl` + `reports/validation_set_report.json` (sha256, counts, overlap checks) |
| Size | 200 examples, 40 per category (same layout as benchmark v1, so per-category numbers are comparable) |
| Targeted slices inside the 200 | failed replication ≥ 18 (≥ 6 per critique target: none / original / replication), limitations with stated caveat not critiqued ≥ 15, reversing follow-ups ≥ 10, near-label wording records ≥ 10. Each is reported separately with its n |
| Topics | new topic list, disjoint from train v1, the planned train v2 additions and benchmark v1 on every topic field (`key, topic, method, baseline, setting_a, setting_b, extension, other_use`) |
| Record phrasing | a third phrasing family per record role, disjoint from training and from benchmark v1 |
| Instructions | a new instruction-template set, disjoint from training and benchmark v1 |
| Gold | `generator_v2.build_completion`, unchanged, so the gold policy is identical to benchmark v1 |
| Validation | schema, grounding and semantic checks (`check_row`, `semantic_check`, `dataset_checks`); 0 failing rows required |
| Freeze | sha256 recorded before any train v2 row exists; never uploaded to Adaption or Kaggle except as private evaluation input |

**Overlap checks** (reported, with thresholds set before building):
- identical prompts: 0;
- shared topic fields: 0;
- shared record openings (first 4 words) with training or benchmark v1: 0;
- maximum record 3-gram Jaccard to any training row: reported, target < 0.5;
- gold sentence-skeleton overlap with training: reported. For comparison, benchmark v1 has 37.1%, and this is expected to stay high because the output format is shared by design.

## 3. Models and runs
All runs use `scripts/run_inference.py` (sha256 recorded), `config/evaluation_kaggle.yaml` (fp16, greedy, max 2,048 new tokens), the same Kaggle T4 setup and the same pinned base `Qwen/Qwen3.5-4B@851bf6e8`.

| Model | Validation v1 | Benchmark v1 |
|---|---|---|
| Baseline (no adapter) | run | already done (outputs sha `b8b3d94c…`) |
| ThreadMind v1 adapter (reference) | run | already done (outputs sha `5b5b2ebe…`) |
| Enhanced adapter | run | run (reported with the development-set caveat) |

GPU estimate from measured runtimes (61.4 s/example baseline, 53.4 s/example v1 on 200 examples): about 3.0-3.5 h per model per 200 examples, so about 13 h for the four new runs. Kaggle quota at 15:33 UTC on 9 Dec: 22.22 h left, refreshing 12 Dec. Smoke runs first (5 examples), as in cycle 1.

## 4. Scoring and reporting
- **Metrics:** the existing `src/threadmind/evaluation/metrics.py` for every model and set. No metric changes between models.
- **Comparisons:** baseline vs v1, v1 vs enhanced, baseline vs enhanced. Each covers overall metrics, the 5 categories (n = 40 each) and the targeted slices (n stated).
- **Paired per-example analysis** (`scripts/paired_analysis.py`, extended): counts of examples improved, unchanged and regressed by error score, with every regressed example ID listed.
- **Uncertainty (planned addition, local):** a paired bootstrap 95% interval for each metric difference, resampling examples. It is reported next to the point estimate. With 200 examples and one greedy run per model, small differences are not distinguishable from noise, and the report will say so.
- **Remaining-error analysis:** rerun `scripts/analyze_remaining_errors.py` (to be generalised to take the set and labels as arguments) for each model.

## 5. Acceptance criteria (set before seeing results)
The enhanced adapter is preferred over v1 only if all of these hold on **validation v1**:
1. The targeted-slice status accuracy improves over v1 for failed replication and for stated caveats.
2. No overall metric falls by more than the bootstrap interval width.
3. Schema validity is ≥ v1 and there are 0 labels outside the schema.
4. Every regressed example is listed and explained in the report.

Benchmark v1 results for the enhanced model are reported but do not decide.

## 6. Limitations that remain
- The validation set is synthetic and produced by the same project and the same gold policy. It tests generalisation to new topics and wording, not to real research records.
- One greedy run per model, so run-to-run variation is not measured.
- The base-model identity question (`togethercomputer/Qwen3.5-4B` vs `Qwen/Qwen3.5-4B`) applies to every adapter.
- An optional real-record pilot, scored by hand, would need source records that you supply with their licences. None are invented for it.
