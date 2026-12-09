# ThreadMind targeted enhancement proposal (cycle 2)

**Status: proposal only.** Nothing in this document has been generated, uploaded or trained. Every step that costs Adaption credits or GPU time is marked **requires approval**. The current adapter (AutoScientist run `dc3d7dda`, weights sha256 `a6d98211…cd0f7`) stays the reference model and is not overwritten.

Evidence base: `reports/THREADMIND_REMAINING_ERROR_ANALYSIS.md` and `reports/eval/remaining_errors_full.json`.

## 1. Error patterns to target
| ID | Pattern | Size on benchmark v1 (ThreadMind) | Baseline on the same examples |
|---|---|---|---|
| A | Failed replication: the original study is set to `uncertain` regardless of the critique target (6 full swaps, 6 original-lowered) | 12/18 examples, 18 status errors | 15/18 examples with status errors |
| C2 | Author-stated caveat (not critiqued) lowers the study to `uncertain` | 14/17 examples | 0/17 |
| B1 | `follow_up` pair that also conflicts is labelled `contradicts` | 5 pairs | 0 missed (3 extra labels) |
| B2 | Relationship label outside the schema (`raises_objection`, `limitations`) | 2 outputs | n/a |

A and C2 cover 32 of 41 status errors. C2 includes both regression examples (TM-BENCH-0127, 0155).

## 2. What train v1 already contains
| Scenario | Train v1 rows | Gold label mix |
|---|---|---|
| Failed replication | 50 | no critique 25 / critique → replication 14 / critique → original 11 |
| Limitations, stated caveat, not critiqued → `supported` | 77 | single_setting 38, small_sample 39 |
| Limitations, critiqued → `uncertain` | 71 | single_setting 28, small_sample 26, few_runs 17 |
| `follow_up` pair that also appears in `contradictions` | 56 pairs | always `follow_up` |
| Labels outside the schema | 0 | - |

The labels are already roughly balanced. The likely gap is **surface variety**:
- Each scenario uses 2-3 phrasings in training. The benchmark uses different ones.
- Training also has no **minimal pairs** that differ only in which record a critique names.

This is a hypothesis to test, not a proven cause.

## 3. Missing or underrepresented scenarios
1. **Minimal pairs for critique targeting.** The same failed-replication scenario appears twice, with the critique naming the original in one copy and the replication in the other. The gold statuses swap with the target. Neither copy is lowered by the failure itself.
2. **Failed replication with no critique** but strong negative wording ("the gain was not seen again", "could not be reproduced"). Both studies stay `supported`. The conflict appears only as `contradicts`, the `contradictions` list and a `disputed` joint claim.
3. **Successful replication plus a critique of either study**, so that `replicates` and critique targeting are learned apart from failure.
4. **Stated-caveat records with varied caveat wording**, not critiqued, gold `supported`, the caveat recorded under `limitations`. Contrast rows add a critique or ≤2 runs, giving `uncertain`.
5. **Follow-ups that reverse the original result**, with varied "responding to a limitation" wording. Label `follow_up` plus a `contradictions` entry. Contrast rows have a plain contradicting study that does not respond to a limitation, labelled `contradicts`.
6. **Label-discipline rows**: record texts that contain words close to other labels or section names ("objection", "limitation", "supports the idea", "replicate"). The gold still uses only the nine schema labels.

## 4. Proposed new training rows (train v2 = train v1 + targeted rows)
All rows are generated **locally**, with a new generator module (`generator_v3_targeted`, planned). It reuses `build_completion` unchanged, so the gold policy stays identical to benchmark v1.

| Block | Rows | Content |
|---|---|---|
| A1 minimal pairs (critique → original / critique → replication) | 80 (40 pairs) | failed replication + critique; statuses follow the critique target |
| A2 failed replication, no critique | 40 | both `supported`; conflict via `contradicts`, `contradictions`, `disputed` |
| A3 successful replication + critique of either study | 30 | `replicates`; only the critiqued study lowered |
| C1 stated caveat, not critiqued | 50 | `supported`; caveat under `limitations` |
| C2 stated caveat + critique, or ≤2 runs | 30 | `uncertain` (contrast for C1) |
| B1 reversing follow-up | 40 | `follow_up` + `contradictions` entry |
| B1c plain contradicting study (contrast) | 20 | `contradicts` |
| B2 label discipline | 30 | near-label wording in records; schema labels only |
| **Total new** | **320** | |

**Dataset balance:**
- Train v2 = 1,020 (v1, unchanged, kept as replay to limit forgetting) + 320 = **1,340 rows**.
- Targeted rows are 24% of train v2.
- The category mix moves toward `conflicting_findings` and `limitations_follow_up`. Their exact counts are reported by `dataset_statistics.py` before upload.

**Wording rules (to protect both held-out sets):**
- New phrasing families for training must not reuse any record opening from benchmark v1 or from the planned validation set. For example, "Re-running … under its original conditions", "Reviewing P00x, this commentary points out", "Objection raised against", "Caveat given by the authors" and "Prompted by the caveat in" are benchmark-only and are excluded from training.
- This is checked with the same opening-overlap and 3-gram Jaccard checks used in `scripts/build_benchmark.py`.
- Topics come from a new topic list disjoint from benchmark v1 and validation topics, or reuse train v1 topics. They never come from benchmark or validation topics.

**Validation of the new rows (free, local):**
- `validate_dataset.py`: schema, grounding and semantic checks.
- Near-duplicate check against v1.
- The gold-rule check: every single-source status matches the ≤2-runs / critique-target rule.
- Rows that fail are dropped and counted.

## 5. Use of Adaption
| Step | Adaption call (verified in `docs/ADAPTION_INTEGRATION.md`) | Cost | Approval |
|---|---|---|---|
| Upload train v2 | `datasets.upload_file(..., processing_mode="raw", column_mapping={"prompt":"prompt","completion":"completion"})` | 0 credits (v1 upload was 0) | **requires approval** (uploads data) |
| Optional: Adaptive Data paraphrase trial on targeted rows only | `datasets.adapt(..., recipe_specification={"recipes":{"prompt_rephrase":true,...}}, job_specification={"max_rows":N}, estimate=True)`, then launch | quote first; pass expansion fields explicitly (the earlier 9-credit overspend came from a saved Expand selection) | **requires approval** after quote |
| Hyperparameter recommendation | `autoscientist.recommend_hyperparams(dataset_id=, model="Qwen/Qwen3.5-4B")` | free; launches nothing | requires approval to call (it creates no run) |
| Training | `autoscientist.create(dataset_id=, model="Qwen/Qwen3.5-4B", training_method="instruction", column_mapping=...)`, new run id, new download folder | **no estimate API**; v1 used a voucher. Cost must be checked in the Adaption app first | **requires approval** |

About the optional paraphrase trial:
- In cycle 1, Adaptive Data rewrote completions, and only 31 of 100 adapted rows passed semantic review.
- So any paraphrase trial applies to prompts only. Every row is re-validated. Rows whose completion or source IDs change are rejected.
- The local generator stays the primary route.

The new adapter is saved under a new path (`models/checkpoints/<new run id>/`). The v1 adapter, its Kaggle dataset and its reports stay unchanged.

## 6. Expected effect (targets, not claims)
These are the outcomes the experiment is designed to test. No improvement is claimed until it is measured.
- Pattern A: fewer failed-replication status errors on benchmark v1 (currently 18), and correct critique targeting on the validation set's failed-replication slice.
- Pattern C2: the stated-caveat-not-critiqued slice keeps `supported` more often than 3/17.
- Pattern B: fewer `follow_up` → `contradicts` confusions (currently 5) and 0 labels outside the schema (currently 2).
- No overall metric on benchmark v1 or the validation set falls below the v1 adapter beyond run-to-run noise. Regressions are listed per example.

## 7. Risks
1. **Overcorrection.** The model could learn "never lower the original", which would break the 4/4 correct critique → original cases. The minimal-pair design and the per-target slice report check for this.
2. **Template overfitting.** New phrasing families can become new shortcuts. Mitigations:
   - several families per scenario;
   - evaluation on a validation set whose phrasings appear in neither training nor benchmark v1.
3. **Benchmark v1 has been used for analysis.** Its error types guided this proposal, so it is no longer fully untouched for an enhanced model. The validation set is the primary independent test, and benchmark v1 results for the enhanced model carry this caveat.
4. **Label-policy disagreement.** The stated-caveat → `supported` rule is debatable (see the analysis, section C). Training to it strengthens a policy choice, not a scientific fact. Decision for the user: keep the policy (recommended for comparability) or define it differently in a future benchmark v2.
5. **AutoScientist variance.** A second run can differ for reasons unrelated to the data (hyperparameter search). Its win rate is measured on data derived from the training set and is not a benchmark result.
6. **Forgetting.** v1 rows are replayed in full, and every category is evaluated.
7. **Base-model identity.** The new run will also train on Adaption's copy of the base model. The `togethercomputer/Qwen3.5-4B` question stays open and applies to both adapters.

## 8. Validation methodology
See `docs/THREADMIND_INDEPENDENT_VALIDATION_PLAN.md`. In short:
- The validation set is built and frozen **before** any targeted training row is generated.
- Three models are scored with the same script and settings: baseline, ThreadMind v1, enhanced. They are scored on the validation set and on benchmark v1.
- Results are reported with sample sizes, per-slice tables, paired improvement and regression counts, and bootstrap intervals.

## 9. Order of work
| Step | Status |
|---|---|
| Error analysis | completed |
| This proposal | completed (awaiting your review) |
| Build and freeze the validation set (local, free) | planned, next |
| Write `generator_v3_targeted` + generate and validate 320 rows (local, free) | planned |
| Upload train v2 raw | **requires approval** |
| AutoScientist run | **requires approval** (cost checked in the Adaption app) |
| Kaggle evaluation: 3 models on the validation set + enhanced on benchmark v1 | **requires approval** (GPU quota, about 3 h per 200 examples per model on a T4) |
