# ThreadMind: Adaption usage log

Transparent record of what was run on Adaption, for the project report and the weekly-challenge post.
Credit balance is read from the documented `available_credits` field of a free
`datasets.invent(estimate=True)` call (raw entries: `reports/credit_ledger.jsonl`).

**Tokens:** the SDK does not return token counts for dataset or training operations (only the
Responses/Chat inference endpoints return `usage`). Token usage for the weekly challenge has to be
read from the Adaption app. Credits and tokens are reported separately and are not converted.

| # | Time (UTC) | Operation | What it did | Quote | Actual credits | Balance after |
|---|---|---|---|---|---|---|
| 0 | 2026-12-07 07:51 | balance check | starting balance | - | 0 | 1550 |
| 1 | 2026-12-07 07:51 | `datasets.invent` rows=100 | Generated 100 ThreadMind-style examples (dataset 629fd884-4009-479d-ac99-9abdcb91bdd5). Domains inferred: academic_education, science | 10 | **10** (1550 → 1540) | 1540 |
| 2 | 2026-12-07 ~07:52 | `datasets.upload_file` seed v0.1 | Uploaded 100 validated local seed rows (dataset 6f9295b7-6ca6-4f01-a1f2-0dcef95a583e); prompt/completion columns detected | none | included in balance check 1540 (no change) | 1540 |
| 3 | 2026-12-07 ~07:55 | `datasets.adapt(estimate=True)` trial 20 rows and full 100 rows | Quotes only | 1 / 1 | 0 | 1540 |
| 4 | 2026-12-07 ~09:10 | `datasets.adapt(estimate=True)` with Expand `similar_rows` 400 and 900 | Quotes only (result would be 500 / 1,000 rows) | 5 / 10 | 0 | 1540 |
| 5 | 2026-12-07 09:10 | `datasets.adapt` on seed with Blueprint (approved as the 1-credit, 100-row run) | **Ran with Expand 900 similar rows** because the earlier estimate call had saved that selection on the dataset and the launch did not override it. Output dataset 1a3d8b31-7809-44f8-94dc-d0ad6746fbc1: 100 adapted seed rows + 900 Expand rows | 1 approved; launch response reported 10 | **10** (1540 → 1530) | 1530 |

**Overspend disclosure:** step 5 spent 10 credits instead of the 1 credit that was approved (9 credits over) because of a workflow bug on my side. Fixed: every adapt call now states its expansion explicitly (`language_expansion: null` when none), and a launch whose reported cost differs from the quote is logged as an error.

| 6 | 2026-12-07 12:29 | Local only: generator v2 + semantic review | 920 new local rows; 78 adapted rows re-reviewed (31 pass semantic checks). No Adaption call | - | 0 | 1530 |

| 7 | 2026-12-07 12:35 | `datasets.upload_file` **raw mode** `threadmind_train_v1.jsonl` | Dataset **6e630b74-c294-474e-a5ee-6dcec19a1eb0**, status succeeded, 1,020 rows remote. File sha256 `f499bf6e53fc3a2786a2f6ffa0a552bb0a51959e44e8cd7d74f00f5a10bf40f4` (unchanged after upload). Downloaded back: all 1,020 prompt/completion pairs identical to local (`original_*` columns); `enhanced_*` null in all rows, so nothing was rewritten. No Adaptive Data, Blueprint, Invent or Expand | none | **0** (1530 → 1530) | 1530 |
| 8 | 2026-12-07 12:40 | `autoscientist.recommend_hyperparams` ×3 (default, Qwen3.5-4B, Qwen3.5-2B) | Free; nothing launched | - | 0 | 1530 |

| 9 | 2026-12-07 ~12:55 | Local only: AutoScientist configuration prepared and checked | `config/autoscientist_train_v1.json`; no Adaption call | - | 0 | 1530 |

| 10 | 2026-12-07 17:50:57 | **AutoScientist run submitted by the user** (not by these scripts) | Run **dc3d7dda-b817-4464-b462-9a21514cf09d**, dataset 6e630b74-c294-474e-a5ee-6dcec19a1eb0, model `Qwen/Qwen3.5-4B`, `training_method` instruction, column mapping `original_prompt` → prompt / `original_completion` → completion, max_iterations 3, target_win_rate 0.7, hyperparams platform-recommended (not overridden). Status `running`, 0 iterations completed when read at ~17:55 UTC | no API estimate; app cost and voucher: **not recorded yet (user to supply)** | **0 so far** (balance 1530 when read after submission; training credits may be charged later) | 1530 |

**Voucher (from the user's app view):** `AdaptYourWorld` voucher activated; the app showed a training cost of **0 credits**. The API run record has no voucher field, so this comes from the dashboard, not the API.

| # | Time (UTC) | Operation | What it did | Quote | Actual credits | Balance after |
|---|---|---|---|---|---|---|
| 11 | 2026-12-07 18:29 | `autoscientist.get` (free read) | Iteration 1 of 3 complete, best_win_rate **0.5053** (target 0.7). Best iteration so far used `n_epochs` 3 (the pre-launch recommendation said 1; AutoScientist changes hyperparameters between iterations), LoRA r16/α32, target modules q,k,v,o,gate,up,down proj. Dashboard showed 33% | 0 (voucher) | 0 | 1530 |
| 12 | 2026-12-07 18:29 → | `scripts/post_training.py` background monitor | Reads run status every 10 min (max 8 h), logs to `reports/training_progress.jsonl`; on success downloads and statically verifies the adapter. Creates no jobs | - | 0 | - |

| 13 | 2026-12-07 19:10 (completed) / 19:19 (read) | `autoscientist.get` (free) | Run **succeeded**: 3/3 iterations, best_win_rate **0.6684** (target 0.7). Best: LoRA r32/α64, dropout 0.05, 4 epochs, lr 1e-4, warmup 0.05, weight_decay 0.01 | 0 (voucher) | 0 | see ledger |
| 14 | 2026-12-07 19:19 | `autoscientist.download` (free) | Archive 160,443,454 bytes, sha256 `33f203a6…a709`; zstd tar despite `.tgz` name. LoRA adapter (`adapter_model.safetensors` sha256 `a6d98211…d0f7`); declares base `togethercomputer/Qwen3.5-4B` | - | 0 | - |

### Totals (Adaption actual, from balance readings)
- Start 1550 → now 1530: **20 credits used** (Invent 10, Adapt + Expand 10).

## Findings so far
- Invent output (100 rows): 54 completions are plain JSON, 45 are JSON inside a markdown code fence, 1 is not recoverable. **0 of 100 match the ThreadMind schema as-is**; the main differences are list items written as strings instead of objects (limitations, unresolved_questions, contradictions) and `overall_confidence: "uncertain"`. The raw file is preserved unchanged.
- Invent records are richer and more varied than the local seed (mostly 5-6 records per prompt), but some rows mention real-world names ("et al" in 12 rows, "doi" in 3, and benchmark names like CIFAR or ImageNet), which the ThreadMind rules forbid for synthetic records. Those rows must be excluded or reviewed.
- Free estimate calls count toward a launch rate limit: an Expand quote returned HTTP 429 ("Rate limit exceeded for launch requests", retry after about 6 minutes).
- `datasets.augment` is only possible after a dataset has been processed (HTTP 409 on the raw upload).
- `adapt(estimate=True)` saves its settings (including Expand) on the dataset; a later launch that omits them reuses them. This is documented but easy to miss.
- Adaptive Data on the seed (Blueprint, rephrase off): 100/100 completions rewritten, about 1.4× longer, +1.0 relationships and +0.45 claims per row on average; label or status set changed in 80 rows; 15 came back wrapped in a code fence (fixed mechanically). **78/100 pass** the ThreadMind validator after fence stripping. Adaption's own quality grade went from **A (10.0) to B (8.0)**, reported as -20%.
- Expand (900 "similar" rows): **230/900 pass** schema and grounding checks. Main failures: a claim marked `disputed` citing one record (552 rows), contradiction not linked to a relationship (98), records not parseable because they are written inline on one line (92), conflicting labels on the same pair (80), numbers not found in cited records (32). Expand also rewrote the prompt instructions: of the 230 passing rows, 193 ask for only part of the ThreadMind keys and 37 ask for a different format (e.g. `studies`, `links`, `synthesis`) while the completion uses the ThreadMind schema.
