# ThreadMind 200-example evaluation: pre-flight audit

Prepared 2026-12-09 05:20 UTC. **Audit and preparation only: no Kaggle job submitted, no GPU used,
no dataset modified.** Raw results: `reports/preflight_200.json`, `reports/eval/full_kernels_diff.json`,
`reports/kaggle_eval_audit.json`.

## Summary
| # | Check | Status |
|---|---|---|
| 1a | Exact duplicate prompts / completions / record texts (benchmark vs training) | **PASS** (0 / 0 / 0) |
| 1b | Shared topic keys and topic content (topic, method, baseline, settings, extension, transfer use) | **PASS** (0) |
| 1c | Near-duplicate record bodies and completions | **PASS** (0 at the thresholds below) |
| 1d | Shared generic observational variable names | **PASS with note** (3 names shared in topic definitions, used by 0 benchmark examples) |
| 1e | Shared source IDs (P001-P006) | **WARNING (by design)** |
| 1f | Template-level overlap of gold answers | **WARNING** (37.1% of gold sentence skeletons occur in training) |
| 2 | Benchmark integrity (200 rows, IDs, categories, gold, hash) | **PASS** |
| 3 | Identical evaluation conditions (prepared notebooks) | **PASS** |
| 4 | Adapter base-model identity | **WARNING (unresolved limitation)** |
| 5 | GPU quota for both runs | **PASS** |
| 6 | Notebooks prepared, not submitted | **PASS** |

No blocker found. Leakage of benchmark examples or reference answers into training: **none detected**.

## Task 1. Training/evaluation overlap

Compared `data/benchmarks/threadmind_bench_v1.jsonl` (200 rows) with both `data/training/threadmind_train_v1.jsonl`
(1,020 rows) and the exact rows Adaption trained on (`data/training/uploaded/6e630b74….jsonl`, `original_prompt` /
`original_completion`).

| Check | Criterion | Count | Example IDs |
|---|---|---|---|
| Exact duplicate prompts | byte-equal prompt | 0 | - |
| Exact duplicate completions | byte-equal gold completion | 0 | - |
| Exact duplicate record texts | byte-equal record `text` (749 benchmark records) | 0 | - |
| Shared record titles | byte-equal title | 0 | - |
| Shared topic keys | `topic_key` | 0 of 28 benchmark topics | - |
| Shared topic content | topic, method, baseline, setting_a/b, extension, other_use | 0 | - |
| Near-duplicate record sections | word 3-gram Jaccard vs every training prompt ≥ 0.5 | 0 (max 0.105 in earlier check) | - |
| Near-duplicate completions | word 3-gram Jaccard vs every training completion ≥ 0.8 | 0; nearest-neighbour Jaccard min 0.251, median 0.350, max 0.533; 5-gram median 0.234 | - |
| Instruction templates | identical instruction text | 0 shared | - |
| Record-text templates | identical skeleton (numbers → N, IDs → P#) | 0 / 749 | - |
| Gold sentence templates | identical skeleton | **822 / 2,217 gold sentences (37.1%)** | all categories |

Notes and leakage risks:
- **Generic variable names.** `water temperature`, `wind speed` (correlational exposure) and `runtime reduction` are defined in both topic banks (benchmark topics `bx-bio-bat-acoustic`, `bx-bio-zebrafish-regen`, `bx-cs-query-opt`). They only appear in text for `correlation`-variant examples, and **no benchmark example uses those topics in that variant**, so no benchmark text contains them through this route.
- **Source IDs.** Every example in both sets labels its records P001…P006. These are local labels with no content; not a leak.
- **Template-level overlap (main risk).** Benchmark gold answers are built by the same completion builder as training, so 37% of gold sentences have wording identical to training sentences apart from numbers and IDs (e.g. "P00x cites P00y but reports no results, so the citation alone does not establish agreement."). Topics, record texts and instructions do not overlap. The benchmark therefore measures whether the model reconstructs relationships, statuses and attributions on new topics and new record wording in the trained output style; it does not measure free-form generalisation. Metrics score labels, record IDs and statuses, not wording, which limits but does not remove this effect.

## Task 2. Benchmark verification
| Check | Result |
|---|---|
| File | `data/benchmarks/threadmind_bench_v1.jsonl`, sha256 **`c8ec0b6503a46e675993769aa57579fc9683682e4d8ace572923757ae8ecc32d`** (matches config and the copy in Kaggle dataset v2) |
| Rows | 200, 0 parse errors |
| IDs | TM-BENCH-0001 … TM-BENCH-0200 in order; 0 duplicates, 0 missing, 0 unexpected |
| Categories | 40 each: relationship_linking, claim_evidence_extraction, conflicting_findings, limitations_follow_up, missing_evidence_uncertainty |
| Reference completions | all 200 present and valid against the output schema; every row has prompt, records, category |
| Full stage selection | `run_inference.py --stage full` returns all 200 in file order |

## Task 3. Identical evaluation conditions
Notebooks are generated from **one template** (`scripts/stage_full_kernels.py`). After normalising the label, the code
differs in exactly two lines, both about the adapter (`reports/eval/full_kernels_diff.json`):
```
- ADAPTER = None
+ ADAPTER = os.path.dirname(find('adapter_config.json'))
- run_inference.py --label LABEL --stage full --config config/evaluation_kaggle.yaml
+ run_inference.py --label LABEL --adapter-dir "$ADAPTER" --stage full --config config/evaluation_kaggle.yaml
```

| Item | Baseline (`threadmind-eval-baseline-full`) | Trained (`threadmind-eval-trained-full`) |
|---|---|---|
| Example IDs | 200, via `--stage full` | same |
| Inference script | `run_inference.py` sha256 `ebf7c2a36e79055b20e61b114b433ca8a97af3f8ae8121872bee1d364116f670` from dataset v2 | same file |
| Base model / revision | `Qwen/Qwen3.5-4B@851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a`, `AutoModelForImageTextToText` (from config) | same |
| Packages | pinned `transformers==5.27.0 peft==0.22.0 accelerate==1.16.0 tokenizers==0.23.3` (torch 2.11.0+cu130 from the Kaggle image, as in both 20-example runs) | same pins |
| Tokenizer | public base tokenizer at the pinned revision | same |
| Generation | `evaluation_kaggle.yaml`: greedy, `enable_thinking=false`, max 2,048 new tokens, fp16, batch 1, seed 20261207 | same file |
| Scoring | `src/threadmind/evaluation/metrics.py` sha256 `5f59cddd9c83c1ff…` (unchanged since 2026-12-07, same as the 20-example scoring) | same |
| GPU | `--accelerator NvidiaTeslaT4`, model pinned to GPU 0 | same |
| Datasets | `threadmind-eval-inputs` v2 | v2 + `threadmind-lora-adapter-v1` v1 |
| Output files | `baseline_full_outputs.jsonl`, `threadmind_eval_baseline_full_outputs.zip`, download dir `reports/eval/kaggle_download_baseline_full/` | `threadmind_full_outputs.jsonl`, `threadmind_eval_threadmind_full_outputs.zip`, `reports/eval/kaggle_download_trained_full/` |
| Visibility | private | private |

Difference from the 20-example stage: the earlier baseline notebooks installed with `pip -U`, which resolved to the same versions; both full notebooks now pin them. `compare_baseline.py` refuses to compare if example IDs, script hash or config differ.

## Task 4. Adapter identity limitation (unchanged, unresolved)
The adapter's `adapter_config.json` names `togethercomputer/Qwen3.5-4B` (not publicly readable, HTTP 401). Inference uses
`Qwen/Qwen3.5-4B@851bf6e8…`. Architecture, tensor shapes and tokenizer vocabulary/merges match; base-weight identity is
**not proven**. Adapter metadata is not edited. Every trained-adapter result must carry this caveat.

## Task 5. GPU estimate (from measured 20-example runs)
Quota read 2026-12-09 05:20 UTC with `kaggle quota`: **1.31 h used, 28.69 h remaining**, refresh 2026-12-12 00:00 UTC. Eval inputs v2 and adapter v1 both `ready`; both 20-example kernels COMPLETE (none running).

| | Measured (20 examples) | Estimate for 200 |
|---|---|---|
| Baseline | 1,450 s generation; 0.44 h quota incl. ~0.04 h setup and load | 200 × 72.5 s ≈ 4.03 h + 0.04 h ≈ **4.1 h** |
| Trained adapter | 1,189 s generation; 0.37 h quota | 200 × 59.4 s ≈ 3.30 h + 0.04 h ≈ **3.3 h** |
| Combined | | **≈ 7.4 h** |
| With 30% margin (longer outputs on some categories) | | **≈ 9.7 h** |
| Remaining after combined (estimate) | | ≈ 21 h of 28.69 h |

Estimates only. Risks: per-example time varies (51-182 s observed); a run that hits the 2,048-token limit takes about 2× longer. My understanding is that Kaggle limits a GPU session to 12 h (not verified on this account); each run is estimated well below that. Running sequentially avoids queueing (the last time two GPU requests overlapped, the second waited about 19 h).

## Task 6. Prepared, not submitted
- `kaggle/push/kernel_baseline_full/` (`threadmind-eval-baseline-full.ipynb`, private)
- `kaggle/push/kernel_trained_full/` (`threadmind-eval-trained-full.ipynb`, private)
- Helper steps `bfpush/bfstatus/bfoutput` and `tfpush/tfstatus/tfoutput` in `scripts/wsl_kaggle_step.sh` (not executed)
- Report template `docs/THREADMIND_200_EVAL_REPORT_TEMPLATE.md`
- No configuration file needed changes; `config/evaluation_kaggle.yaml` and the Kaggle datasets are unchanged.

## Decisions needed
1. Approve running baseline full, then trained full, sequentially (≈ 7.4 h estimated, free quota).
2. Accept the template-level overlap as a stated limitation, or ask for a differently worded benchmark v2 first (a new benchmark would invalidate comparison with the 20-example results).
