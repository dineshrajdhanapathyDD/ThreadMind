# ThreadMind-Val v1: data quality and independence audit

Source of every number: `reports/validation_set_report.json`, written by `python scripts/build_validation_set.py` (build, 2026-12-09) and re-verified with `--check` against the frozen file.

**Frozen file:** sha256 `1be7b1a8eb4f5f2b9e0955eedf8471c41151331f36b3f7b06776be83109a2307`.

**Reference data the script read (read only):**
- train v1: 1,020 rows, sha256 `f499bf6e…40f4`, unchanged;
- benchmark v1: 200 rows, sha256 `c8ec0b65…c32d`, unchanged;
- every other JSONL under `data/`: 4,614 rows. These are the seed, generator outputs, Adaption downloads and held-back candidates.

**Result:** all 26 hard gates passed, and the file was frozen only after they passed.

## 1. Data quality
| Check | Result |
|---|---|
| Valid JSONL | 200 lines, 200 JSON objects |
| Required schema fields, valid JSON completions, output JSON Schema | 0 rows with errors |
| Unique validation IDs | 200 unique, prefix `TM-VAL-` |
| Valid source references (claims, relationships, limitations, contradictions, progression, unresolved questions) | 0 unknown IDs |
| Numbers in gold traceable to cited records | 0 unsupported numbers |
| Relationship labels within the 9-label schema | yes (0 outside) |
| Evidence statuses within the 4-status schema | yes (0 outside) |
| Semantic checks (disputed needs disagreement, direction of "outperformed", supported needs results, agreement edges need results) | 0 rows with errors |
| Gold-label rule re-derived independently from record text and gold edges | 0 rows violate it |
| Duplicate example prompts (dataset_checks) | 0 |
| Near-duplicates within the set (3-gram Jaccard ≥ 0.85) | 0 |
| Duplicate records inside one example | 0 |
| Record texts repeated across different examples | 110 of 729 (reported, not a gate; benchmark v1: 127 of 749) |
| Warnings | none |

## 2. Independence from training and benchmark v1
| Check | vs train v1 | vs benchmark v1 |
|---|---|---|
| Identical prompts (also vs all 4,614 other data rows) | 0 | 0 |
| Identical completions (also vs all other data rows) | 0 | 0 |
| Identical record texts | 0 | 0 |
| Record-text skeletons (numbers and IDs masked) shared | 0 | 0 |
| Record openings (first 4 words) shared | 0 | 0 |
| Record titles shared | 0 | 0 |
| Max record 3-gram Jaccard to any row (gate < 0.5) | 0.101 | 0.101 |
| Mean nearest-row record 3-gram Jaccard | 0.075 | 0.069 |
| Topic strings shared, any of 12 text fields | 0 | 0 |
| Instruction templates shared | 0 | 0 |
| Benchmark- and training-distinctive phrases (17 checked, e.g. "Re-running", "Caveat given by the authors", "Prompted by the caveat", "Objection raised against", "A replication attempt of", "To address the limitation") | 0 hits | 0 hits |

## 3. Overlap that exists, and its effect on independence
| Overlap | Size | Why it exists | Effect |
|---|---|---|---|
| Gold sentence templates | 35.7% of gold sentence skeletons occur in train v1 (35.6% in benchmark v1) | The gold is built by the same `build_completion` as training. This is the output contract | A model that learned the training output wording gains on any set with this gold, including this one. Absolute scores are inflated by format learning. Differences between models remain comparable because all are scored on the same gold |
| Gold-label policy | identical | Kept unchanged on purpose (`docs/THREADMIND_GOLD_LABEL_POLICY.md`) | The set tests the same policy the adapter was trained on. It cannot show whether the policy itself is right |
| Scenario taxonomy | all 11 category/variant combinations also exist in training and benchmark | Same 5 categories and reasoning patterns | The set tests generalisation to new topics and wording **within** known scenario types, not to new kinds of reasoning |
| Record header format, `OUTPUT_KEYS_HINT`, `RULES` | identical | Input contract | Same for every model |
| Record roles and record types | identical vocabulary | Same schema | Same as above |
| Generator authorship | same project, same `_measure` and ID-assignment code | Built locally with the existing tooling | Wording diversity is lower than in real literature. Unknown shared regularities may remain that no surface check detects |

**Conclusion.**
- The checks establish **surface independence**: no shared text, records, record templates, topics, titles or instructions, and no distinctive phrases. The 3-gram similarity is low (max 0.101).
- They do **not** establish full independence. The output templates, the gold policy, the scenario taxonomy and the generator code are shared by design.
- So the set measures transfer to new topics and wording under the same task definition. It does not measure transfer to real research.

## 4. Guards against contamination
- **Read-only on disk.** `data/validation/threadmind_val_v1.jsonl`, `MANIFEST.json` and the `.sha256` file are read-only.
- **Rebuild cannot overwrite.** `scripts/build_validation_set.py` refuses to overwrite and exits 3 if a rebuild differs.
- **Training and upload scripts check every row.** `src/threadmind/dataset/guards.py` raises `HeldOutDataError` for any row that:
  - has a `TM-VAL-` or `TM-BENCH-` ID or a held-out version;
  - is marked `split=validation`/`benchmark` or `do_not_train`;
  - has a prompt or completion byte-identical to a validation or benchmark row;
  - or comes from a file under `data/validation/`.
- **Where the guard is wired in:** `scripts/build_training_set.py` (before writing), `scripts/upload_training_raw.py` (pre-checks) and `scripts/upload_dataset.py` (prepare).
- **Tests:**
  - `tests/test_validation_set.py` checks that the guard blocks validation rows, a copied validation prompt, benchmark rows and the validation path, and that train v1 passes cleanly;
  - it also checks the hash, the read-only flag, the byte-identical rebuild, the topic disjointness, the zero exact overlap, the slice sizes and the gold policy.
- **Not guarded:** files built by future scripts that bypass these entry points. Any new training script must call `assert_trainable`; this is stated in `guards.py`.
