# ThreadMind remaining-error analysis (200-example stage)

Source: `reports/eval/remaining_errors_full.json`, produced by `python scripts/analyze_remaining_errors.py`. The script is read-only and makes no model calls.
Inputs: the frozen benchmark v1, train v1, the recorded outputs of both full runs, and `reports/eval/paired_full.json`. Each input is listed with its sha256 in the JSON.
Record roles (original study, failed replication, follow-up, critique target) come from the **gold** relationship edges, not from text matching.

This is a synthetic benchmark. Every cause below is a **hypothesis** consistent with the data. None was tested by retraining.

## 0. The gold evidence-status rule
Both generators (`generator_v2.build_completion`, reused by `generator_bench`) apply one rule. A single-source claim is `uncertain` if its record has ≤2 runs **or** is the target of a critique. Otherwise it is `supported`.

Under this rule:
- A failed replication does not lower either study by itself.
- An author-stated caveat (single setting, small sample) does not lower the study either.

Of ThreadMind's 41 evidence-status errors, 28 are `supported → uncertain` and 13 are `uncertain → supported`. The model is too cautious more often than too confident.

| Variant | ThreadMind status errors |
|---|---|
| conflicting_findings / failed_replication | 18 |
| limitations_follow_up / small_sample | 9 |
| limitations_follow_up / single_setting | 5 |
| missing_evidence_uncertainty / external | 4 |
| claim_evidence_extraction / base | 3 |
| conflicting_findings / settings | 2 |

The two patterns below (A and C2) account for 32 of the 41 errors.

## A. Failed replication: evidence attribution (highest priority)
**Facts:**
- The benchmark has 18 failed-replication examples. ThreadMind has status errors in 12 of them (18 errors). The baseline has status errors in 15 of them.
- Outcome by gold critique target:

| Critique target (gold) | Gold status (original / replication) | n | ThreadMind outcome |
|---|---|---|---|
| none | supported / supported | 7 | 6 **original lowered to uncertain**, 1 correct |
| the replication | supported / uncertain | 7 | 6 **full swap** (original uncertain, replication supported), 1 correct |
| the original | uncertain / supported | 4 | 4 correct |

**Pattern.** In 16 of 18 examples the adapter's output matches one fixed shortcut: "when a replication fails, the original study becomes `uncertain` and the replication stays `supported`". The output ignores which record the critique targets. The shortcut happens to match gold only when the critique targets the original (4 of 4). It fails when the critique targets the replication, and when there is no critique (12 of 14). TM-BENCH-0081 is one of the 6 full swaps.

**The training data does not teach this shortcut.**
- Train v1 has 50 failed-replication rows: 25 with no critique (both `supported`), 14 critiquing the replication, 11 critiquing the original.
- Across all 204 `conflicting_findings` rows, critiques target the replication 50 times and the original 46 times.
- So the label balance is close to even. The shortcut is not a label-frequency artefact of this category.

**What differs between training and benchmark is the wording.**

| Record | Train v1 openings | Benchmark openings |
|---|---|---|
| Failed replication | "A replication attempt of P00x…", "Repeating the protocol of P00x…" | "Re-running P00x under its original conditions… so the reported gain was not seen again" |
| Critique | "A methodological commentary on…", "This critique of…", "Commenting on…" | "Reviewing P00x, this commentary points out…", "Objection raised against P00x:…" |

**Hypothesis (not proven):** the adapter learned status assignment tied to the training phrasings. On unseen phrasings it falls back to a prior that a contradicted earlier result is the weak one. Two observations fit this:
- The 20-example report found that critiques target the earliest record in 79% of all training rows (292 of 370) across categories.
- The adapter does not link "Reviewing P001" to P001 as the critique target. It still writes the `critiques` relationship correctly (relationship F1 0.991 in this category), but does not carry it into the status.

**Distinctions the model must learn** (each is a separate fact in the records):
1. **Original study status:** lowered only by ≤2 runs or a critique aimed at the original.
2. **Replication study status:** lowered only by ≤2 runs or a critique aimed at the replication.
3. **Replication success or failure:** expressed by the relationship (`replicates` vs `contradicts`), the `contradictions` list and a `disputed` joint claim, **not** by lowering either study.
4. **Criticism:** the `critiques` edge points from the commentary to its named target. Only that target's status changes.
5. **Follow-up research:** `follow_up` responds to a stated limitation. It changes neither study's status.

## B. Relationship classification
**B1. `follow_up` predicted as `contradicts` (5): TM-BENCH-0129, 0146, 0153, 0155, 0157.**
- All five are `limitations_follow_up` examples where the follow-up's result reverses the original. In every case the gold also lists the pair under `contradictions`.
- Gold policy for such a pair is the relationship label `follow_up` plus an entry in `contradictions`. This holds in all 56 such pairs in train v1 and all 12 in the benchmark.
- The adapter put the conflict into the relationship label instead. It did record the contradiction, so contradiction F1 is not hurt.
- Wording again differs. Training follow-ups open "To address the limitation…" / "Responding to the stated limitation…". All 40 benchmark follow-ups open "Prompted by the caveat in P00x…".
- The baseline included the gold `follow_up` label in all 5. In 3 of them it also added a second label for the same pair: `critiques` in 0129, `contradicts` in 0146 and 0155.

**B2. Labels outside the schema (2).**
- TM-BENCH-0076: `raises_objection`. The source record opens "Objection raised against P003: …", so the model copied the record's wording into the label.
- TM-BENCH-0153: `limitations`. The output used a section name as a relationship label.
- Train v1 contains no labels outside the 9-label schema.
- These are format failures. They are caught by schema validation (schema validity 0.99) and are not silently accepted.

The nine labels and the rule that separates each from its neighbours:

| Label | Use when | Not when |
|---|---|---|
| supports | an independent study in another setting agrees | it repeats the same protocol (`replicates`) |
| contradicts | a study reports the opposite result **and** is not a response to a stated limitation | it answers a stated limitation (`follow_up`, conflict goes in `contradictions`) |
| extends | it adds a component to the original method and measures it | it only reuses the method (`uses_same_method`) |
| replicates | same protocol, same setting, result reproduced | the result is not reproduced (`contradicts`) |
| critiques | a commentary raises a methodological concern about the named record, with no new data | it reports new measurements |
| uses_same_method | same method applied to a different question | it adds a component (`extends`) |
| follow_up | designed to address a limitation stated in the earlier record | it simply disagrees (`contradicts`) |
| unrelated | different topic or question | it shares the method (`uses_same_method`) |
| insufficient_evidence | the records cannot establish a relation (e.g. a citation only) | a relation is stated with data |

## C. Regression examples
These are the only 2 of 200 examples where ThreadMind has more errors than the baseline. The error count per example is relationship misses + extras, claim-set misses + extras, status errors, schema failure, invalid IDs and unsupported claims.

**TM-BENCH-0127 (limitations_follow_up / single_setting): baseline 0 errors, ThreadMind 1.**
- P001 (2010) compares structure-aware decoding 3.6 vs plain sampling 3.1 with 40 musicians, 9 runs, and states a caveat.
- P002 is a follow-up with 120 non-musicians (3.4 vs 3.0). P003 extends P001.
- Gold: all three claims `supported`, P002 `follow_up` P001, P003 `extends` P001.
- ThreadMind got the relationships and claims right but set P001 to `uncertain`. The baseline kept it `supported`.

**TM-BENCH-0155 (limitations_follow_up / single_setting): baseline 3, ThreadMind 4.**
- P002 (2010) reports 3.6 vs 3.1 with a caveat. The P001 follow-up reverses it (2.9 vs 3.1). P003 is a discussion with no data.
- Gold: P002 `supported`, P001 `supported`, P003 `insufficient`, a joint `disputed` claim, `follow_up` P001→P002 and the pair under `contradictions`.
- ThreadMind made two errors:
  - It labelled the pair `contradicts` instead of `follow_up` (B1).
  - It lowered P002 to `uncertain`.
- The baseline gave both labels (one extra), added a wrong `unrelated` edge, and kept the statuses.
- Both models missed the joint `disputed` claim.

**C2. Shared cause: a stated caveat makes the adapter lower the study.**
- The benchmark has 17 `limitations_follow_up` examples where the original is not critiqued and its gold status is `supported`. ThreadMind lowered it to `uncertain` in **14 of 17** (all 9 small_sample, 5 of 8 single_setting). The baseline lowered it in 0 of the 17.
- Train v1 has 77 rows that teach "stated caveat, not critiqued → `supported`".
- The benchmark caveat wording ("Caveat given by the authors: …", "Prompted by the caveat in P00x") does not occur in training.
- The two regressions are instances of C2, one combined with B1.

**Label-policy note (open decision).**
- The 20-example report already flagged this policy as debatable. A study whose authors state that only one setting or a small sample was used could reasonably be called `uncertain`.
- The benchmark is frozen, so its gold is not changed.
- The enhancement data should follow the existing policy so that evaluation stays consistent. Whether to keep this policy in a future benchmark v2 is a decision for the user.

## D. Smaller groups (not prioritised)
- `missing_evidence_uncertainty / external` status errors (4).
- Extra `insufficient_evidence` relationships (6).
- Missed relationships in `relationship_linking` (5, incl. `replicates` predicted as `supports` in TM-BENCH-0029).
- Missed contradictions in TM-BENCH-0128, 0131 and 0138.
- False-positive contradictions in TM-BENCH-0006 and 0198.
- 1 unsupported claim in TM-BENCH-0123.

Example IDs are in `reports/THREADMIND_200_EXAMPLE_EVALUATION_REPORT.md` section 6.

## E. What this analysis does not show
- It does not prove the wording-shift cause. Testing that needs a held-out set whose wording is new to the model in a controlled way (see `docs/THREADMIND_INDEPENDENT_VALIDATION_PLAN.md`).
- It does not show behaviour on real research records.
- It used benchmark v1 to find error types. From now on, benchmark v1 has informed development decisions. Any enhanced model must therefore also be scored on a new, untouched validation set, and benchmark v1 results for it must be reported with this caveat.
