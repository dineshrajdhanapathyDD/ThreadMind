# ThreadMind gold-label policy (cycle 2)

**Decision (2026-12-09): the gold-label policy of benchmark v1 is kept unchanged for this cycle.** It applies to train v1, benchmark v1, the validation set ThreadMind-Val v1 and any cycle-2 training rows. Labels are not reinterpreted silently. A change would need a new benchmark version and a new validation version, each with its own version name and sha256.

## Where the policy is implemented
`src/threadmind/dataset/generator_v2.build_completion`. Benchmark v1 (`generator_bench`) and the validation set (`generator_val`) call this same function unchanged, so all three datasets carry identical gold logic.

## Evidence status of a single-source claim about an experimental record
| Condition (from the supplied records) | Gold status |
|---|---|
| The record is the target of a critique (a `critiques` edge points at it) | `uncertain` |
| The record reports 2 or fewer runs/replicates | `uncertain` |
| Otherwise | `supported` |

Consequences:
1. **A stated caveat alone does not lower a study.** If the authors themselves say "only one setting was examined" or "the sample was small", the study stays `supported` unless it is critiqued or has ≤2 runs. The caveat is recorded under `limitations` (stated in that record).
2. **A failed replication alone lowers neither study.** The conflict appears as:
   - a `contradicts` relationship from the repeat to the original;
   - an entry in `contradictions`;
   - a joint claim marked `disputed`.
3. **A critique lowers only the record it names.** It never lowers the other study in the pair.
4. **A follow-up that reverses a result keeps the label `follow_up`.** The conflict goes in `contradictions` and in a joint `disputed` claim, not in the relationship label.

Other statuses:
- `insufficient`: claims based on citations, withheld sources, announcements without numbers, discussions or causal readings of correlations.
- `disputed`: joint claims over conflicting records.

## Why it is kept
- Comparability: baseline, ThreadMind v1 and a future enhanced adapter must be scored against the same gold as benchmark v1.
- Changing the policy now would make cycle-1 and cycle-2 results incomparable.

## Known disagreement (open for a future benchmark revision)
- A reasonable annotator could mark a study with an author-stated restriction as `uncertain`. The constants file defines `uncertain` as "reported with stated caveats". That definition is broader than what the generator implements.
- The adapter's most frequent remaining error is exactly this case: 14 of 17 benchmark-v1 examples (`reports/THREADMIND_REMAINING_ERROR_ANALYSIS.md`, C2).
- So part of that error count reflects a policy choice, not only model behaviour.
- Options for a later revision (not decided):
  - keep the rule;
  - mark stated caveats `uncertain`;
  - score this case separately.
- Any revision would be **benchmark v2 / validation v2**. The frozen v1 files are not edited.

## Checks that enforce the policy
- `scripts/build_validation_set.py` re-derives the rule independently from the record texts and gold edges for every single-source claim on an experimental record. A mismatch blocks freezing. Result for ThreadMind-Val v1: 0 rows violate it.
- `tests/test_validation_set.py`:
  - `test_gold_policy_caveat_alone_keeps_supported` checks that stated caveats without a critique stay `supported`;
  - `test_failed_replication_status_follows_critique_target` checks that statuses follow the critique target, never the failure itself.
