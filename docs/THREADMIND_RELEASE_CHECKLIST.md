# ThreadMind release checklist

**Status: preparation only. Nothing is uploaded, published or made public without your explicit approval.** Detailed licence findings and the folder layout are in `docs/RELEASE_GUIDE.md`. This checklist tracks what is done and what is still open.

## 1. Release options
| Option | What it is | Must say | Extra work |
|---|---|---|---|
| **A. Adapter only** (recommended first) | `adapter_config.json` + `adapter_model.safetensors` (sha256 `a6d98211…cd0f7`) + tokenizer files from the AutoScientist archive | "LoRA adapter, not a standalone model; load on `Qwen/Qwen3.5-4B`" in the first paragraph | none beyond the cards |
| **B. Merged weights** (optional) | `PeftModel.from_pretrained(base, adapter).merge_and_unload()` saved as safetensors | "weights modified from `Qwen/Qwen3.5-4B` (Apache-2.0)" | merge on a GPU machine, then re-run at least the 20-example stage and confirm the outputs match the adapter results before calling it equivalent. **Requires approval** (GPU) |

Whether the challenge accepts an adapter as "open weights" is unconfirmed. Publishing both, clearly labelled, covers either answer.

## 2. Blocking items
| Item | Status |
|---|---|
| Base-model identity. The adapter declares `togethercomputer/Qwen3.5-4B` (HTTP 401, not public); evaluation used `Qwen/Qwen3.5-4B@851bf6e8` | **open**. Ask Adaption. Until answered, the model card states the mismatch. `adapter_config.json` is **not** edited silently. If it is changed after Adaption confirms, the change and the confirmation are recorded in the model card and `reports/USAGE_LOG.md` |
| Source-code licence | completed: **Apache-2.0** (`LICENSE`, `NOTICE`; scope in `docs/LICENSING.md`). Covers code, frontend, backend, infrastructure and docs, **not datasets** |
| Training-data licence (train v1) | **pending, your decision** (e.g. Apache-2.0 or CC-BY-4.0). Not covered by the source-code licence. It also applies to the original rows in Adaption's upload export `data/training/uploaded/6e630b74….jsonl` (`enhanced_*` columns are `null`; no Adaption-generated text; no ownership implied), which stays excluded until then |
| Benchmark licence (bench v1) | **pending, your decision** |
| Adaption Invent / Adapt / Expand downloads | **excluded** from the Apache-2.0 grant until Adaption's output terms are verified; not part of any release |
| Validation set ThreadMind-Val v1 | **private**; excluded from every release (only its manifest may be shared) |
| Training-data provenance | completed. 100 seed + 920 generator-v2 rows, all generated locally. No Adaption Invent, Expand or adapted rows. No third-party text |
| 200-example paired evaluation | completed (`reports/THREADMIND_200_EXAMPLE_EVALUATION_REPORT.md`) |
| Release approval recorded in `reports/USAGE_LOG.md` | **requires approval** |

## 3. Documents to include
- [ ] **Model card** (`README.md` in the release folder):
  - base model + pinned revision, LoRA settings (r32, α64, dropout 0.05, 4 epochs, lr 1e-4) and AutoScientist run id;
  - 200-example results table with the synthetic-benchmark statement;
  - remaining-error summary, base-identity caveat, 37.1% template overlap, intended use and out-of-scope use (not validated on real research).
- [ ] **Dataset card**: train v1 (1,020 rows, sha256), composition, generator versions, validation results, synthetic flag, licence once chosen. Benchmark v1 card: 200 rows, held out, never uploaded to Adaption.
- [ ] **Evaluation report**: `reports/THREADMIND_200_EXAMPLE_EVALUATION_REPORT.md` + `reports/model_comparison.json` + `reports/THREADMIND_REMAINING_ERROR_ANALYSIS.md`.
- [ ] **Known limitations**: synthetic data only; held-out phrasing errors (analysis A, B, C2); single greedy run; base identity; template overlap.
- [ ] **Reproducibility**:
  - `scripts/run_inference.py` (sha256 `ebf7c2a3…f670`), `config/evaluation_kaggle.yaml`, pinned package versions (`reports/eval/*_full_pip_freeze.txt`);
  - benchmark sha256 and output sha256s;
  - scoring commands: `ingest_kaggle_outputs.py` → `evaluate_model.py` → `compare_baseline.py` → `paired_analysis.py`.
- [ ] `LICENSE` (Apache-2.0 text) and `NOTICE`, with attribution to the Qwen team / Alibaba Cloud and a statement that the model was fine-tuned from `Qwen/Qwen3.5-4B`.
- [ ] Model card and dataset card state the licences separately: the adapter (follows the Apache-2.0 base), the source code (Apache-2.0) and each dataset (as approved). They must not imply that a dataset is Apache-2.0 because the code is.

## 4. Hugging Face checklist
- [ ] Repo name agreed (proposed `threadmind-research`, under your account), created **private** first.
- [ ] Front matter: `license: apache-2.0`, `base_model: Qwen/Qwen3.5-4B`, `library_name: peft`, `tags: [lora, scientific-literature, synthetic-data]`.
- [ ] Files uploaded and sha256 re-checked after download from the Hub.
- [ ] Load test from the Hub on a clean environment reproduces at least one recorded output (smoke stage).
- [ ] No secrets: no `.env`, `kaggle.json`, tokens or `reports/adaption_*` files in the folder.
- [ ] Switch to public. **Requires approval.**

## 5. Kaggle checklist
- [ ] Kaggle Model `<user>/threadmind-research/transformers/<variation>` created **private**.
- [ ] Same files, cards and licence as the Hugging Face release; sha256 checked.
- [ ] Optional: make the evaluation notebooks public with outputs (they currently use private datasets `threadmind-eval-inputs` v2 and `threadmind-lora-adapter-v1` v1).
- [ ] Switch to public. **Requires approval.**

## 6. Not part of this release
- The enhanced adapter (cycle 2). It is released only after the validation plan's acceptance criteria are met, as a separate, versioned model.
