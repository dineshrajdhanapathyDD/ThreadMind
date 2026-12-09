# Kaggle evaluation readiness report

Prepared 2026-12-07 19:35 UTC. Read-only audit: nothing was uploaded, no notebook was created or run on Kaggle,
no AWS resource was created, no Adaption job was started. Raw evidence: `reports/kaggle_cli_check.log`,
`reports/kaggle_cli_check2.log`, `reports/kaggle_eval_audit.json`, `reports/checkpoint_verification.json`,
`reports/adapter_base_compat.json`, `reports/benchmark_overlap_vs_uploaded.json`.

## 1. Kaggle authentication

| Check | Result |
|---|---|
| CLI location | WSL Ubuntu 24.04.3, project venv `.venv/bin/kaggle` (git-ignored). Not on the default PATH of a non-interactive shell; commands below use the full path. |
| `kaggle --version` | Kaggle CLI 2.2.5 |
| Credentials | `~/.kaggle/credentials.json` present in WSL (contents not read or printed). No `KAGGLE_*` env vars. No Kaggle credentials on the Windows side. |
| `kaggle kernels list --mine` | Works: 3 notebooks for `dineshrajdhanapathy` (newest `notebook687919b76c`, last run 2026-12-07 18:49 UTC; `kernels status` on it returns 404, so it has no committed run session). |
| `kaggle datasets list --mine` | Works: no datasets yet. |
| `kaggle quota` | GPU 0.00 h used / 30.00 h, TPU 0 / 20 h; refresh 2026-12-12 00:00 UTC. |
| Needed commands (from installed `--help`) | `datasets create -p FOLDER` (private unless `-u/--public`), `datasets version -m NOTES -p FOLDER`, `datasets status`, `kernels push -p FOLDER [--accelerator NvidiaTeslaT4] [--no-run]`, `kernels status KERNEL`, `kernels output KERNEL -p PATH`, `kernels pull`, `models create`, `models instances create`. All present. |
| Metadata formats | From `kaggle kernels init` / `datasets init` templates: kernel fields `id, title, code_file, language, kernel_type, is_private, enable_gpu, enable_tpu, enable_internet, machine_shape, dataset_sources, …`; dataset fields `title, id, licenses`. |

Note: `--accelerator NvidiaTeslaT4` is described by the CLI as "GPU T4 x2". `run_inference.py` pins the model to GPU 0, so both models run on one T4.

## 2. Project file audit (`reports/kaggle_eval_audit.json`: 15/15 checks pass)

| Item | Path | Status |
|---|---|---|
| Evaluation zip | `kaggle/threadmind-eval-inputs.zip` (sha256 `dcb12c31…09cd`) | Rebuilt today after the loader change below. Entries: `MANIFEST.json`, `evaluation_kaggle.yaml`, `run_inference.py`, `threadmind_bench_v1.jsonl`. Manifest SHA-256 values match every entry and match the current project files. |
| Notebook | `kaggle/threadmind_eval_smoke.ipynb` | Baseline only, smoke stage only, uses `--config config/evaluation_kaggle.yaml`; its file paths match the zip. |
| Kaggle config | `config/evaluation_kaggle.yaml` | Differs from `config/evaluation.yaml` only in `model.dtype` (float16 vs bfloat16). |
| Inference script | `scripts/run_inference.py` | Baseline and ThreadMind use the same script and the same YAML; only `--adapter-dir` differs. |
| Benchmark | `data/benchmarks/threadmind_bench_v1.jsonl` | 200 rows, 40 per category, sha256 matches config. |
| Benchmark vs training | `reports/benchmark_overlap_vs_uploaded.json` | Checked against the exact rows Adaption trained on: 0 identical prompts, 0 identical completions, 0 shared topic/method/setting terms, max 3-gram Jaccard 0.105. |
| Scoring | `scripts/evaluate_model.py`, `scripts/compare_baseline.py`, `src/threadmind/evaluation/metrics.py`, `scripts/ingest_kaggle_outputs.py` | Present; tests 48 passed. `compare_baseline.py` refuses runs with different configs. |
| Secrets | zip, notebook, staged push folders | No `.env`, API keys, Kaggle/HF/AWS credentials or state files. No training data in the zip. |
| Staged CLI folders | `kaggle/push/dataset/`, `kaggle/push/kernel/` | Prepared locally (git-ignored); dataset private by default, kernel `is_private: true`, `enable_gpu: true`, `enable_internet: true`. Not uploaded. |

Changes made during this audit (scripts/config only; no data changed):
- `run_inference.py` now loads `AutoModelForImageTextToText` first for **both** models. The adapter's tensors are named `base_model.model.model.language_model.layers.*`, the `Qwen3_5ForConditionalGeneration` layout; loading the causal-LM class first could leave the adapter unattached. The script still fails if no LoRA module is injected.
- `evaluation.yaml` and `evaluation_kaggle.yaml` gained `load_classes` and `adapter_base_aliases: [togethercomputer/Qwen3.5-4B]` (see section 3). Both files changed identically.

## 3. Training status: COMPLETED

| Field | Value (from `reports/training_run.json`, API) |
|---|---|
| Run | `dc3d7dda-b817-4464-b462-9a21514cf09d`, status **succeeded**, completed 2026-12-07 19:10:13 UTC |
| Iterations | 3 of 3 |
| best_win_rate | **0.6684** (target 0.7 not reached; AutoScientist's own head-to-head evaluation on data derived from the training set, not our benchmark) |
| best_hyperparams | LoRA r 32, α 64, dropout 0.05, 4 epochs, lr 1e-4, cosine (min_lr_ratio 0.1), warmup 0.05, weight_decay 0.01, max_grad_norm 1.0, batch max, train_on_inputs false, modules q/k/v/o/gate/up/down_proj |
| Monitor | `reports/post_training.log`: running → 1/3 (0.5053) → 2/3 (0.6684) → succeeded at 19:19 UTC read. It downloaded the archive, then **failed to extract** it: the file is a zstd-compressed tar named `.tgz`, which Python 3.13 `tarfile` cannot read. Extracted manually with `tar --zstd` in WSL. |

Artifact (`reports/checkpoint_verification.json`, static checks **pass** with one warning):

| Item | Value |
|---|---|
| Archive | `models/checkpoints/dc3d7dda-….tgz`, 160,443,454 bytes, sha256 `33f203a6ff1d5e68c9b0dca5264d5604bc0dc775cb3298df7ae172993640a709` (unchanged after extraction) |
| Files | `adapter_config.json`, `adapter_model.safetensors`, `README.md`, `chat_template.jinja`, `config.json`, `preprocessor_config.json`, `processor_config.json`, `special_tokens_map.json`, `tokenizer.json`, `tokenizer_config.json`, `trainer_state.json` |
| Format | **LoRA adapter** (`peft_type` LORA, `task_type` CAUSAL_LM). Not a standalone model; needs the base model. |
| adapter_model.safetensors | 169,907,160 bytes, sha256 `a6d98211bfbfc187353ac37c9e052391df0218f83e6a03cb82d981cc8e4cd0f7`, 256 F32 tensors (128 lora_A + 128 lora_B), rank 32 |
| Config vs best_hyperparams | r 32, α 64, target modules all match |
| Coverage | MLP adapters on all 32 layers; attention adapters on the 8 full-attention layers (3, 7, …, 31), as expected for this hybrid architecture |
| trainer_state.json | 84 steps, 4 epochs; eval_loss 0.0547 → 0.0148 → 0.0066 → 0.0045 → 0.0044 |
| **Warning** | `base_model_name_or_path` is `togethercomputer/Qwen3.5-4B` (the training provider's copy; HTTP 401, not public), not `Qwen/Qwen3.5-4B`. Architecture compared with the public `Qwen/Qwen3.5-4B` at revision `851bf6e8…`: all structural config fields match and every adapter tensor shape fits (`reports/adapter_base_compat.json`). Weight identity cannot be verified from here. |

Interpretation notes: the very low eval_loss (0.0044) on template-generated data suggests the model fits the training templates closely; whether that generalises is what the held-out benchmark tests. AutoScientist's 0.6684 win rate is not a benchmark result.

## 4. Missing files or blockers

| Item | Status |
|---|---|
| Kaggle dataset with eval inputs | Not created (awaiting approval) |
| Kaggle notebook | Not created (awaiting approval) |
| Adapter on Kaggle | Not uploaded (needs separate approval); needed only for the ThreadMind smoke test |
| `post_training.py` extraction | Fails on zstd archives under Python 3.13; worked around in WSL. Not blocking. |
| Base-model name in adapter | Warning, not blocking for evaluation. For the release, the model card must state that training used the provider's copy of Qwen3.5-4B and the adapter was evaluated on `Qwen/Qwen3.5-4B@851bf6e8`; changing `base_model_name_or_path` in the release copy needs your decision. |
| Notebook needs Internet | Yes: `pip install` and downloading `Qwen/Qwen3.5-4B` from Hugging Face. |

## 5. Exact next commands (run only after approval)

From Windows PowerShell (or drop the `wsl -e bash -lc '…'` wrapper inside WSL):

```bash
P="$(git rev-parse --show-toplevel)"   # repository root (run inside the repo in WSL)
K="$P/.venv/bin/kaggle"

# A. Create the PRIVATE dataset (no -u flag, so it stays private)
"$K" datasets create -p "$P/kaggle/push/dataset"
"$K" datasets status dineshrajdhanapathy/threadmind-eval-inputs        # wait for "ready"

# B. Push and run the baseline-only smoke notebook on GPU T4 (private kernel)
"$K" kernels push -p "$P/kaggle/push/kernel" --accelerator NvidiaTeslaT4
"$K" kernels status dineshrajdhanapathy/threadmind-eval-baseline-smoke  # repeat until complete

# C. Download outputs
mkdir -p "$P/reports/eval/kaggle_download"
"$K" kernels output dineshrajdhanapathy/threadmind-eval-baseline-smoke -p "$P/reports/eval/kaggle_download"
```
Then on Windows: `python scripts\ingest_kaggle_outputs.py reports\eval\kaggle_download\threadmind_eval_smoke_outputs.zip --label baseline`.

## 7. Executed: baseline smoke test (approved 2026-12-07)

| Step | Result | Evidence |
|---|---|---|
| Private dataset `dineshrajdhanapathy/threadmind-eval-inputs` | Created 19:36 UTC with `datasets create` (no `-u`). Status `ready`. 4 files; sizes identical to local (bench 1,246,626 B). Anonymous API view returns **HTTP 403** → not public. No adapter, no training data. | CLI output, `datasets files` |
| Kernel `dineshrajdhanapathy/threadmind-eval-baseline-smoke` | Pushed v1 with `--accelerator NvidiaTeslaT4`, private (`is_private: true`), Internet on. RUNNING 19:40 → **COMPLETE** by 19:49 UTC | `kernels status` |
| GPU used | **0.17 h** of 30 h (29.83 h remaining) | `kaggle quota` before (0.00 h) and after |
| Base model download + load | **Pass.** `Qwen/Qwen3.5-4B` @ revision `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a`, class `AutoModelForImageTextToText` (first choice, no fallback), dtype float16, load 89.3 s, 8.46 GiB GPU memory after load, single GPU (`device_map {"": 0}`) | `baseline_smoke_meta.json` |
| Hardware / software | 2 × Tesla T4 visible (14.56 GiB each, compute 7.5), driver 580.178.04, CUDA 13.0; torch 2.11.0+cu130, transformers 5.27.0 | `nvidia_smi.txt`, `pip_freeze.txt` |
| Inference | **Pass.** 5/5 outputs, none hit the 2,048-token limit. Total 454 s | `baseline_smoke_outputs.jsonl` |
| Unexpected operations | None. Kernel log has 0 tracebacks/errors/warnings, no upload or push; 255 "Downloading" lines are the model download progress | `threadmind-eval-baseline-smoke.log` |
| Adapter / trained model | Not uploaded, not run | - |
| Downloaded to | `reports/eval/kaggle_download/` (+ archived copy `reports/eval/archive/baseline_smoke_20261207T195317Z.zip`) | - |

Fingerprints (SHA-256):
| File | SHA-256 |
|---|---|
| Benchmark (local and the copy the kernel used) | `c8ec0b6503a46e675993769aa57579fc9683682e4d8ace572923757ae8ecc32d` (identical) |
| `run_inference.py` (local and kernel copy) | `1fa385242717c80c…` (identical) |
| `baseline_smoke_outputs.jsonl` | `5a0e2c59044bdaf43ef8e2968c1c3bd91ea059e88840a2abb0ddeed67a858fef` |
| `baseline_smoke_meta.json` | `fce0e866f041b522…` |
| Results zip (archived) | `9e05917259b84e497a5d210073050970d52481bc35b9294935b5d000984178b0` |
| Kernel log | `9bd063ba6efe464b…` |

Per example (functional check; 5 examples are **not** a result to report):
| Example | JSON strict | Schema errors | Claims | Unsupported | Claims matching a gold source set | In / out tokens | Seconds | Tokens/s | Peak GiB |
|---|---|---|---|---|---|---|---|---|---|
| TM-BENCH-0001 | yes | 3 | 4 | 0 | 3 | 544 / 1,053 | 180.2 | 5.8 (first call warm-up) | 8.78 |
| TM-BENCH-0002 | yes | 4 | 3 | 0 | 0 | 653 / 1,304 | 86.0 | 15.2 | 8.68 |
| TM-BENCH-0003 | yes | 0 | 3 | 0 | 0 | 536 / 931 | 62.0 | 15.0 | 8.64 |
| TM-BENCH-0004 | yes | 0 | 3 | 0 | 2 | 422 / 922 | 61.3 | 15.0 | 8.63 |
| TM-BENCH-0005 | no (wrapped in a ```json fence; recovered) | 3 | 3 | 0 | 1 | 508 / 970 | 64.2 | 15.1 | 8.64 |

Aggregate over these 5 (baseline, smoke): JSON strict 0.8, lenient 1.0, schema-valid 0.4; relationship macro-F1 0.4954; claim F1 0.4138; evidence attribution accuracy 0.4615; unsupported claim rate 0.0; hallucinated ID rate 0.0; overall-confidence accuracy 0.2. All 10 schema errors are the same issue: `research_progression[].step` written as text instead of an integer.

Findings that affect the next stages:
1. **Stage subsets are not stratified.** `run_inference.py` takes the first N benchmark rows, and the benchmark is ordered by category, so smoke (5) and short (20) contain only `relationship_linking`. The full 200 is unaffected. Proposed fix (needs approval, changes the script → new private dataset version): stage subsets = an equal number per category (smoke 1 per category; short 4 per category). The baseline smoke would then be re-run on the new subset so both models see identical examples.
2. **Speed measured:** ~15 tokens/s after warm-up on T4 fp16; ~60-90 s per example. Full stage estimate: 200 × ~70 s ≈ 4 h per model (estimate from 4 examples), within the 12 h session limit and 29.8 h quota.

## 8. Executed: balanced sampling + balanced baseline smoke + private adapter upload (approved 2026-12-07)

### 8.1 Balanced stage sampling
- `run_inference.py` (sha256 `ebf7c2a36e79055b20e61b114b433ca8a97af3f8ae8121872bee1d364116f670`) selects the first N/5 rows of each category in benchmark file order; the full stage returns all 200 rows unchanged (asserted).
- Smoke IDs: `TM-BENCH-0001, 0041, 0081, 0121, 0161` (one per category). Short IDs: `0001-0004, 0041-0044, 0081-0084, 0121-0124, 0161-0164` (four per category). Saved in `reports/eval/stage_example_ids.json`.
- Each run now records `example_ids`, `categories` and `run_inference_sha256` in its meta file; `compare_baseline.py` refuses to compare runs whose IDs, script hash or config differ.
- The earlier unbalanced baseline smoke run is preserved in `reports/eval/unbalanced_smoke_v1/` and is superseded.

### 8.2 Private eval dataset, version 2
`threadmind-eval-inputs` new version created 19:58 UTC (`datasets version`, still private: anonymous view HTTP 403). Files and sizes: MANIFEST 489 B, evaluation_kaggle.yaml 1,199 B, run_inference.py 8,952 B, benchmark 1,246,626 B. Local zip sha256 `c7bd02ef0591d38e…`; audit 15/15 pass.

### 8.3 Balanced baseline smoke (kernel version 2)
| Item | Value |
|---|---|
| Kernel | `threadmind-eval-baseline-smoke` v2, T4, private; RUNNING 20:01 → COMPLETE 20:11 UTC |
| GPU used | 0.17 h this run; **0.34 h total, 29.66 h remaining** (refresh 2026-12-12) |
| Script and inputs the kernel used | `run_inference.py` sha256 `ebf7c2a3…` (matches local), benchmark `c8ec0b65…c32d`, config `ed8d64d7…` (both match local) |
| Model | `Qwen/Qwen3.5-4B@851bf6e8…`, `AutoModelForImageTextToText`, float16, 1 × T4, load 86.9 s, 8.46 GiB after load |
| Log | 0 tracebacks/errors/warnings, no upload/push operations |
| Outputs | `baseline_smoke_outputs.jsonl` sha256 `4d9f4ad595765e146ff5c0c2349a32b796ee218458e3d29e7edf3cd342403be8`; meta `7c7612d2…`; results zip `e7a96d5d73d2960adaa68cb9de01f91ad82617cd7ec33a606be6feb2f834df0e`; log `8b753d3b…` |

| Example | Category | JSON strict | Schema errors | Claims | Unsupported | Matching gold source set | In / out tokens | s | tok/s | Peak GiB |
|---|---|---|---|---|---|---|---|---|---|---|
| 0001 | relationship_linking | yes | 3 | 4 | 0 | 3 | 544 / 1,053 | 181.8 | 5.8 (warm-up) | 8.78 |
| 0041 | claim_evidence_extraction | yes | 3 | 3 | 0 | 2 | 408 / 808 | 51.5 | 15.7 | 8.62 |
| 0081 | conflicting_findings | yes | 0 | 3 | 0 | 2 | 430 / 1,123 | 71.0 | 15.8 | 8.65 |
| 0121 | limitations_follow_up | yes | 3 | 4 | 0 | 1 | 502 / 1,181 | 74.4 | 15.9 | 8.66 |
| 0161 | missing_evidence_uncertainty | yes | 0 | 2 | 0 | 1 | 461 / 868 | 55.2 | 15.7 | 8.63 |

Aggregate over these 5 (functional check only): JSON strict 1.0, schema-valid 0.4 (all 9 errors: `research_progression[].step` as text), relationship macro-F1 0.6463, claim F1 0.3333, evidence attribution accuracy 0.6429, contradiction detection (example) F1 0.667, unsupported claim rate 0.0, hallucinated ID rate 0.0, overall-confidence accuracy 0.6.

### 8.4 Private adapter dataset `dineshrajdhanapathy/threadmind-lora-adapter-v1`
Created 20:21 UTC with `datasets create` (no `-u`); status ready; anonymous view **HTTP 403** (private). Downloaded back and every file's SHA-256 matched the staged copy.

| File | Bytes | SHA-256 |
|---|---|---|
| adapter_model.safetensors | 169,907,160 | `a6d98211bfbfc187353ac37c9e052391df0218f83e6a03cb82d981cc8e4cd0f7` |
| adapter_config.json | 10,269 | `7876bc8353ca8b3dfafefd3f795b7e5675445eb70d2cb9ae9c45896764cb405f` |
| tokenizer.json | 19,989,325 | `06b9509352d2af50381ab2247e083b80d32d5c0aba91c272ca9ff729b6a0e523` |
| tokenizer_config.json | 1,192 | `00c0a0c2700bb5f6b600311294743cfe0a0f76afbe14458241340da426e935e2` |
| special_tokens_map.json | 325 | `b29440bc6626015f7fa12f476d4dc197bb55ae3a17b1b736d436166746708c10` |
| chat_template.jinja | 7,651 | `2424952d53b6b63c3aee1d9a7aad3c32b7def9fee6c27b5def9dea86f607dc7a` |
| config.json | 2,939 | `f1ef30f22f2eb596ec8b3ff0d8c5e6dfd71c49274389780d8e2036b5276debb5` |
| preprocessor_config.json | 443 | `3a159dfec9978a186a72ba085e0ad6a050f3968d8b364218d7bd13f5c89381f2` |
| processor_config.json | 1,191 | `d89ef49ce9cd37fbf510158e13c1ef063d9286411c1ec9049932dbe0487143b1` |
| ADAPTER_MANIFEST.json | 2,594 | `4fb4333c51a494cdb9644bbbad5b838f25bc6ff4d27341542f0b2b0f901e5b5d` |

All files are byte-identical copies from archive `33f203a6…a709`; `adapter_config.json` was **not** edited. Excluded: `README.md` (auto-generated card), `trainer_state.json` (training log). Scanned: no secrets, no training or benchmark text. Adapter inference has **not** been run.

### 8.5 Base-model identity: UNRESOLVED COMPATIBILITY RISK
- `adapter_config.json` names `togethercomputer/Qwen3.5-4B`; that repo returns HTTP 401 (not public). The adapter is evaluated on `Qwen/Qwen3.5-4B@851bf6e8…`. **Base-weight identity is not proven.**
- Evidence gathered (does not resolve the risk): structural config fields and every adapter tensor shape fit the public base (`reports/adapter_base_compat.json`).
- Archive files differ from the public repo files byte-wise (`reports/adapter_files_vs_public_base.json`). Content comparison (`reports/adapter_tokenizer_vs_public_base.json`):
  - tokenizer vocabulary (248,044) and merges (247,587) identical; normalizer identical;
  - archive has 7 extra added tokens (ids 248070-248076, audio/TTS tokens) absent from the public tokenizer;
  - pre-tokenizer regex differs (`\p{L}+` vs public `[\p{L}\p{M}]+`); the training and benchmark texts contain 0 combining-mark characters, so splitting of our texts is unaffected;
  - decoder flags differ (`add_prefix_space`, `trim_offsets`, `use_regex`); decoding impact not tested;
  - chat template: archive omits the public template's "No user query found" guard; irrelevant for our single-user-turn prompts.
- `run_inference.py` loads the tokenizer from the public base for **both** models, so baseline and ThreadMind use identical tokenization.
- To resolve: ask Adaption whether `togethercomputer/Qwen3.5-4B` is byte-identical to `Qwen/Qwen3.5-4B` (and at which revision). Until then, every reported result carries this caveat.

## 9. Executed: ThreadMind trained-model smoke test (approved 2026-12-08)

**FUNCTIONAL SMOKE-TEST RESULTS (5 examples). Not final benchmark performance.**

| Item | Value |
|---|---|
| Kernel | `dineshrajdhanapathy/threadmind-eval-threadmind-smoke` v1, private, T4, Internet on; RUNNING 06:14 → COMPLETE 06:24 UTC |
| Inputs | `threadmind-eval-inputs` **version 2** (same as the balanced baseline) + `threadmind-lora-adapter-v1` **version 1** |
| GPU | 0.16 h this run; **0.50 h used, 29.50 h remaining** |
| Example IDs | TM-BENCH-0001, 0041, 0081, 0121, 0161: identical to the baseline (checked from both meta files) |
| Script | `run_inference.py` sha256 `ebf7c2a36e79055b20e61b114b433ca8a97af3f8ae8121872bee1d364116f670`, identical to the baseline |
| Config | identical to the baseline (`config` objects equal); benchmark `c8ec0b6503a46e675993769aa57579fc9683682e4d8ace572923757ae8ecc32d` |
| Model | `Qwen/Qwen3.5-4B@851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a`, `AutoModelForImageTextToText`, float16, 1 × T4; transformers 5.27.0 (same as baseline), peft 0.22.0 |
| Adapter | `adapter_model.safetensors` sha256 `a6d98211…d0f7` (matches upload); **128 LoRA modules injected**; no load errors |
| Base caveat | Recorded in the run: "adapter declares base 'togethercomputer/Qwen3.5-4B'; loaded on Qwen/Qwen3.5-4B@851bf6e8… (recorded alias)". Adapter metadata not edited. Base-weight identity **not proven**. |
| Log | 0 tracebacks. Messages: pip dependency-resolver notice, unauthenticated HF Hub download warning, peft `torchao` version UserWarning (torchao not used), nbformat/nbconvert warnings. None are model or adapter errors. No upload/push operations. |
| Outputs | `threadmind_smoke_outputs.jsonl` sha256 `c7a3d4ad2cf1ee102f0657fa2e9c597e5105a9c58d6382d3202d986610ba11cd`; results zip `d90c885f1c2322936c73006a8b0dbae684f75952dae14db698b1e60b5991d018`; meta `defb1088…`; kernel input hashes in `reports/eval/threadmind_smoke_inputs.json` |

Comparison on the same 5 examples (`reports/model_comparison_smoke.json`, produced by `compare_baseline.py --stage smoke` after its ID/script/config identity checks passed):

| Metric (functional smoke test, n = 5) | Baseline | ThreadMind | Difference |
|---|---|---|---|
| JSON validity (strict) | 1.0 | 1.0 | 0.0 |
| Schema validity | 0.4 | 1.0 | +0.6 |
| Relationship macro-F1 | 0.6463 | 1.0 | +0.3537 |
| Claim extraction F1 | 0.3333 | 0.8571 | +0.5238 |
| Evidence attribution accuracy | 0.6429 | 1.0 | +0.3571 |
| Evidence status accuracy (matched claims) | 0.5556 | 0.8571 | +0.3015 |
| Contradiction detection F1 (example) | 0.6667 | 1.0 | +0.3333 |
| Contradiction pair F1 | 0.4 | 1.0 | +0.6 |
| Unsupported claim rate (lower is better) | 0.0 | 0.0 | 0.0 |
| Made-up (hallucinated) ID rate (lower is better) | 0.0 | 0.0 | 0.0 |
| Overall confidence accuracy | 0.6 | 1.0 | +0.4 |

Observations:
- ThreadMind outputs are shorter (562-660 tokens vs 808-1,181 for the baseline) and all pass the schema; the baseline's errors were `research_progression.step` as text.
- One error: in TM-BENCH-0081 ThreadMind swapped the evidence status of two claims (marked P003 uncertain and P001 supported; gold is the reverse), i.e. it applied a critique to the wrong record.
- Decoding was slower with the unmerged adapter: about 10.8 tokens/s vs 15.8 for the baseline; seconds per example were similar because outputs were shorter.
- Caution in interpreting: five examples is far too few to estimate performance; the benchmark shares the output format and gold-wording style with the training data (by design), so strong agreement on structure is expected; training eval_loss was 0.0044. The 20- and 200-example stages are needed before any claim, and the base-identity caveat applies to every ThreadMind number.

## 10. 20-example stage: BLOCKED in Kaggle queue (2026-12-08)

- Staged both private kernels with `scripts/stage_short_kernels.py` (stage names changed smoke → short only; same script `ebf7c2a3…`, same datasets: eval inputs v2, adapter v1). Sample verified: 20 unique IDs, 4 per category, each ID's category matches the benchmark (`reports/eval/short_stage_ids.json`).
- Pushed `threadmind-eval-baseline-short` (private, T4). Status has been **QUEUED** from before 09:36 UTC until at least 10:28 UTC. GPU quota unchanged at 0.50 h used / 29.50 h left, so it has not started.
- ThreadMind short kernel staged but **not pushed** (sequential runs, so both models run under the same conditions and only one GPU session is requested at a time).
- No results exist for the 20-example stage. Not resubmitted, to avoid a duplicate run.
- Re-polled on user instruction: still **QUEUED** at 11:46, 12:08 and 13:13 UTC (about 3.5 h in queue). No error reported; `kernels logs` returns nothing; GPU quota still 0.50 h used / 29.50 h left. Stopped polling and awaiting user decision. ThreadMind short kernel still not pushed.
- **PAUSED by user decision (2026-12-08, after 13:13 UTC).** No polling, no cancel, no resubmit, no ThreadMind submission until explicit approval. The baseline short run is left in place on Kaggle (last seen QUEUED at 13:13 UTC; GPU 0.50 h used / 29.50 h left at that time). Preserved unchanged: benchmark `threadmind_bench_v1.jsonl` (sha256 `c8ec0b65…c32d`) and the 20 IDs in `reports/eval/short_stage_ids.json`; private datasets `threadmind-eval-inputs` v2 and `threadmind-lora-adapter-v1` v1; `run_inference.py` sha256 `ebf7c2a3…f670`; base revision `Qwen/Qwen3.5-4B@851bf6e8…`; private kernels `threadmind-eval-baseline-short` (pushed, queued) and the staged, unpushed `kaggle/push/kernel_tm_short/`. Note: if Kaggle starts the queued baseline run on its own while paused, it will use GPU quota (estimate about 0.3 h); its outputs will be left on Kaggle until resume is approved.

- **Resumed on user approval (2026-12-09).** The queued baseline short run had completed while paused (GPU 0.50 → 0.94 h). Its outputs were downloaded and verified (20 IDs, same script/config/versions). The trained-adapter kernel was staged as `threadmind-eval-trained-short` (the earlier unpushed `kernel_tm_short` was not used; pip pinned to the baseline's recorded versions; one extra final cell writes per-example JSON files) and pushed once: RUNNING 04:37 → COMPLETE 04:59 UTC, GPU 0.94 → 1.31 h (**28.69 h remaining**). Results: `reports/THREADMIND_20_EXAMPLE_EVALUATION_REPORT.md`.

## 11. 200-example stage (2026-12-09)
- Baseline full `threadmind-eval-baseline-full` v1: pushed 05:38 UTC, COMPLETE by 09:13 UTC. GPU 1.31 → 4.77 h (**3.46 h**). Verified: 200/200 outputs, IDs TM-BENCH-0001–0200, script `ebf7c2a3…`, revision `851bf6e8…`, transformers 5.27.0, 0 tracebacks, 0 empty, 0 hit max tokens; outputs sha256 `b8b3d94c8c128a8d82034a39a4526c4f45de0463cd7e41fa038bab615ccf170a`. Scored (`reports/baseline_results.json`).
- Trained full `threadmind-eval-trained-full` v1: pushed ~09:44 UTC (after baseline COMPLETE), QUEUED until ~12:30, RUNNING at 13:36 UTC; GPU 4.77 → 5.86 h so far (**~1.09 h**, est. ~3.3 h total).
- **Monitoring PAUSED by user at 13:36 UTC.** Poller stopped. The Kaggle run itself was not cancelled and keeps running on Kaggle; outputs not downloaded or scored; no comparison report yet. Base-model identity caveat applies.

## 6. Recommended order
1. Approve A + B + C (baseline smoke, 5 examples, free GPU, about 0.2-0.5 GPU-hours of the 30 h quota, estimate).
2. I ingest and show: loading class, GPU, memory, seconds/example, tokens, JSON validity, attribution.
3. Approve uploading the adapter as a new **private** version of the same dataset (`datasets version`), then the ThreadMind smoke run with the identical config.
4. Compare both smoke results; then approve the 20-example stage, then 200.
5. Release decisions (adapter base-name handling, licences) only after the full comparison.
