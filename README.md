# ThreadMind — Research Intelligence Platform

*Turning fragmented research into connected knowledge.*

ThreadMind reconstructs scientific knowledge from 3–6 fragmented research records: claims, evidence status,
relationships (supports, contradicts, extends, replicates, critiques, uses_same_method, follow_up, unrelated,
insufficient_evidence), contradictions, limitations, research progression and unresolved questions, with every claim
attributed to supplied record IDs.

The model is a LoRA adapter on `Qwen/Qwen3.5-4B`, trained with Adaption AutoScientist on 1,020 synthetic examples and
evaluated on a separate 200-example synthetic benchmark on Kaggle.

**Live demo:** https://main.dlo4jqk5zjy0t.amplifyapp.com (demo mode: recorded outputs, no live inference)

![Overview](docs/screenshots/01-overview.png)

## Status (verified artifacts only)
| Item | Status |
|---|---|
| Training data `threadmind_train_v1` (1,020 rows, 5 categories, 7 domains) | done, validated |
| Adaption: Invent, Adaptive Data + Blueprint + Expand, raw upload | done (20 credits); generated rows excluded after validation |
| AutoScientist SFT run `dc3d7dda…` | succeeded; best win rate 0.6684 (platform metric) |
| 20-example paired evaluation (historical) | done; small sample, kept separate from the 200-example results |
| 200-example paired evaluation | done; see table below and `reports/THREADMIND_200_EXAMPLE_EVALUATION_REPORT.md` |
| Remaining-error analysis | done (`reports/THREADMIND_REMAINING_ERROR_ANALYSIS.md`) |
| Web app (this repo, `app/`) | demo mode over recorded outputs; live inference not configured |
| Public demo on AWS | deployed 2026-12-10 (stack `threadmind-demo`, us-east-1); acceptance tests passed (`docs/DEPLOYMENT_REPORT.md`) |
| Independent validation set ThreadMind-Val v1 | built and frozen: 200 rows, sha256 `1be7b1a8…2307`, read-only (`docs/THREADMIND_VAL_V1_DATASET_CARD.md`, `reports/THREADMIND_VAL_V1_INDEPENDENCE_AUDIT.md`) |
| Three-model evaluation on the validation set | prepared (`config/evaluation_validation_v1.yaml`, `scripts/evaluate_validation.py`); no model run yet; Kaggle runs require approval |
| Gold-label policy | unchanged for cycle 2 (`docs/THREADMIND_GOLD_LABEL_POLICY.md`) |
| Targeted Adaption enhancement | planned; credits and training require approval (`docs/THREADMIND_ENHANCEMENT_PROPOSAL.md`) |
| Hugging Face / Kaggle model release | pending: base-identity answer, data licence and approval (`docs/THREADMIND_RELEASE_CHECKLIST.md`) |

### 200-example results (synthetic benchmark, same 200 example IDs, one greedy run per model)
| Metric | Baseline | ThreadMind |
|---|---:|---:|
| Schema validity | 0.380 | 0.990 |
| Strict JSON validity | 0.595 | 1.000 |
| Relationship macro-F1 | 0.396 | 0.971 |
| Claim extraction F1 | 0.399 | 0.896 |
| Evidence attribution accuracy | 0.648 | 0.968 |
| Evidence status accuracy | 0.638 | 0.928 |
| Contradiction F1 (example / pair) | 0.680 / 0.538 | 0.942 / 0.925 |
| Unsupported claim rate (lower is better) | 0.0065 | 0.0017 |
| Invalid source ID rate | 0 | 0 |
| Confidence accuracy | 0.615 | 0.935 |
| Mean seconds per example | 61.4 | 53.4 |

These numbers come from a synthetic benchmark and do not show performance on real research documents.

The largest remaining errors are:
- **Failed replications:** 12 of 18 have evidence-status errors, and 6 are full swaps like TM-BENCH-0081.
- **Stated caveats:** a stated caveat lowers a study to `uncertain` in 14 of 17 cases.
- **Relationship labels:** 5 `follow_up` pairs are labelled `contradicts`, and 2 outputs use labels outside the schema.
- **Regressions:** 2 of 200 examples (TM-BENCH-0127, 0155) have more errors than the baseline.

**Caveats.** All records are synthetic. Benchmark gold answers share sentence templates with training. The adapter
metadata names `togethercomputer/Qwen3.5-4B` while evaluation uses `Qwen/Qwen3.5-4B@851bf6e8`; base-weight identity is
not proven.

## Adaption Integration
ThreadMind used two Adaption services through the official Python SDK (`adaption` 0.20.0): **Adaptive Data** and **AutoScientist**. The verified API surface, calls and credit log are in [docs/ADAPTION_INTEGRATION.md](docs/ADAPTION_INTEGRATION.md) and [reports/USAGE_LOG.md](reports/USAGE_LOG.md). In total, 20 Adaption credits were used (balance 1,550 → 1,530).

![How ThreadMind used Adaption Adaptive Data and AutoScientist](docs/architecture/threadmind-adaption-workflow.png)

Every Adaption call is shown in order, with its dataset or run ID, rows and credits, the local controls around it, and what was rejected. Editable source: [threadmind-adaption-workflow.drawio](docs/architecture/threadmind-adaption-workflow.drawio). The full end-to-end architecture covers data, training, evaluation, AWS and planned live inference: [docs/THREADMIND_ARCHITECTURE.md](docs/THREADMIND_ARCHITECTURE.md).

### A. Adaptive Data
| Step | Adaption operation | Rows | Credits | Outcome |
|---|---|---:|---:|---|
| 1 | [Invent](https://docs.adaptionlabs.ai/adaptive-data/invent-a-dataset/): generate a dataset from a prompt | 100 | 10 | 0 of 100 rows passed ThreadMind's schema and grounding validation after normalisation; **excluded** |
| 2 | Upload the locally generated seed (100 rows) | 100 | 0 | input for step 3 |
| 3 | [Adaptive Data](https://docs.adaptionlabs.ai/adaptive-data/configure-adaptive-data/) with a Blueprint ([`config/blueprint.md`](config/blueprint.md)) plus [Expand](https://docs.adaptionlabs.ai/adaptive-data/expand-data/) by 900 similar rows | 1,000 | 10 | 78/100 adapted rows and 230/900 expanded rows passed schema checks. 31 adapted rows passed semantic review, but their prompts were identical to seed rows. Adaption's own quality grade went from A to B. **All excluded** |
| 4 | Raw upload of the final training set `threadmind_train_v1` | 1,020 | 0 | downloaded back and verified byte-identical; used for AutoScientist |

**The final 1,020-row training set contains no Invent, Adapt or Expand rows.** It is 100 seed rows (ThreadMind generator v1) plus 920 rows (generator v2), all produced by this repository's scripts and validated locally:
- 0 rows with errors;
- the dataset ID in step 4 is the one AutoScientist trained on.

Adaptive Data mattered in a different way. Its outputs showed that free-form generation and rewriting did not keep ThreadMind's strict JSON output contract:
- source IDs had to stay exact;
- numbers had to trace back to the cited records;
- the evidence-status rules had to hold.

That finding is why the larger training set was built with a local, rule-checked generator.

**Dataset coverage:**
- **5 categories,** 204 rows each:
  - `relationship_linking`: how records support, extend, replicate, critique or are unrelated to each other;
  - `claim_evidence_extraction`: claims and their evidence status;
  - `conflicting_findings`: contradictions, failed replications, setting-dependent results;
  - `limitations_follow_up`: stated limitations and the follow-up studies that address them;
  - `missing_evidence_uncertainty`: correlation offered as causation, unreported results, sources that are not supplied.
- **7 research domains:**

  | Domain | Rows |
  |---|---:|
  | physics | 151 |
  | machine learning | 149 |
  | environmental science | 147 |
  | biology | 146 |
  | artificial intelligence | 144 |
  | computer science | 143 |
  | interdisciplinary | 140 |

> **Synthetic data.** Every training, benchmark and validation record is synthetic and template-generated, and every record is flagged `synthetic`. None is a real publication, author, dataset, venue or DOI. The data is not real-world research data.

### B. AutoScientist
| | |
|---|---|
| Run | `dc3d7dda-b817-4464-b462-9a21514cf09d`, status `succeeded` (2026-12-07, 17:50 → 19:10 UTC) |
| Base model | `Qwen/Qwen3.5-4B` (Apache-2.0) |
| Method | supervised fine-tuning (`training_method: instruction`) on the [raw, non-adapted](https://docs.adaptionlabs.ai/autoscientist/run-on-non-adapted-data/) 1,020-row dataset, with an explicit prompt/completion column mapping |
| Iterations | 3 of 3 completed; AutoScientist chose the recipe (hyperparameters were left at their defaults) |
| Best recipe | LoRA r 32, alpha 64, dropout 0.05, 4 epochs, learning rate 1e-4 (cosine, warmup 0.05), all attention and MLP projections |
| Best win rate | **0.6684** (target 0.70, not reached within 3 iterations) |
| Output | a LoRA adapter (`adapter_config.json` + `adapter_model.safetensors`), [downloaded](https://docs.adaptionlabs.ai/autoscientist/download-the-model/) and hash-verified. It is **not a standalone model** and loads on top of `Qwen/Qwen3.5-4B`. The weights are not in this repository |

**About the win rate:**
- The 0.6684 is AutoScientist's internal training metric. It is the adapted model's head-to-head win rate against the base model on evaluations derived from the training dataset ([Interpreting results](https://docs.adaptionlabs.ai/autoscientist/interpreting-results/)).
- It is **not** a benchmark score and **not** a measure of accuracy on real research.
- ThreadMind's own evaluation of the adapter ran separately on Kaggle T4 GPUs on the held-out benchmark (results above).

### C. End-to-end workflow
```mermaid
flowchart TD
    R["Research knowledge requirements<br/>(output schema, 9 relationship labels, evidence rules)"]
    subgraph AD["Adaption Adaptive Data"]
        I["Invent: 100 rows"]
        X["Adapt + Blueprint + Expand: 1,000 rows"]
    end
    G["Dataset generation and expansion<br/>local generators v1 + v2: 100 + 920 rows"]
    V{"Dataset validation<br/>schema, grounding, semantic checks"}
    U["Raw upload to Adaption<br/>threadmind_train_v1, 1,020 rows"]
    A["Adaption AutoScientist<br/>Qwen3.5-4B, SFT, 3 iterations"]
    L["LoRA adapter<br/>(best win rate 0.6684, internal metric)"]
    E["ThreadMind evaluation on Kaggle T4<br/>200-example synthetic benchmark vs baseline"]
    P["Research Intelligence Platform<br/>recorded outputs, demo mode"]
    Q[("ThreadMind-Val v1<br/>200 examples, frozen, local only")]
    F["Future three-model evaluation<br/>(planned; no model run yet)"]

    R --> I
    R --> X
    R --> G
    I --> V
    X --> V
    G --> V
    V -- "Adaption outputs failed the checks: excluded" --> X2["not used for training"]
    V -- "1,020 rows, 0 errors" --> U --> A --> L --> E --> P
    Q -. "never uploaded or trained on" .-> F
```

### D. What Adaption contributed
- **Managed training without our own GPU setup.** AutoScientist searched the training recipe over 3 iterations and returned a downloadable LoRA checkpoint from a single API call on a raw upload. Training needed no local GPU, and no hyperparameters were tuned by hand.
- **A dataset-quality check.** Adaptive Data's quality grading, together with ThreadMind's validators applied to the Invent, Adapt and Expand outputs, showed early that generic generation would not respect the strict, source-grounded JSON contract. That shaped the decision to build a rule-checked local generator for the 920 additional rows.
- **A reproducible, auditable workflow.**
  - Every Adaption call is scripted (`scripts/invent_dataset.py`, `adapt_dataset.py`, `upload_training_raw.py`, `train_autoscientist.py`).
  - Credit cost was quoted with `estimate=True` before each paid step.
  - Every uploaded dataset was downloaded back and verified.
- **Model experimentation.** The run record shows the recipe that was tried and the best win rate. Together with the separate Kaggle benchmark, this gives the baseline-versus-adapted comparison above. The same flow is planned for a targeted cycle 2 ([enhancement proposal](docs/THREADMIND_ENHANCEMENT_PROPOSAL.md)). It has not been run and needs approval for credits.

**What Adaption is not used for:**
- **No inference.** The web app and the planned public demo do **not** call Adaption, or any model, for inference. They show recorded outputs from the Kaggle evaluation runs, and `/api/research/analyze` returns 503.
- **No held-out data uploaded.** The benchmark and the ThreadMind-Val v1 validation set were never uploaded to Adaption or used for generation, adaptation or training. The training and upload scripts refuse held-out rows (`src/threadmind/dataset/guards.py`).

Official documentation: [Adaption docs](https://docs.adaptionlabs.ai/) · [Adaptive Data overview](https://docs.adaptionlabs.ai/adaptive-data/overview/) · [AutoScientist overview](https://docs.adaptionlabs.ai/autoscientist/overview/) · [Python SDK](https://github.com/adaptionlabs/adaption-python)

## Dataset and Evaluation Transparency
| Dataset | Rows | Purpose | Location | Shared with Adaption |
|---|---:|---|---|---|
| Training set `threadmind_train_v1` | 1,020 | AutoScientist fine-tuning | `data/training/threadmind_train_v1.jsonl` | yes: uploaded raw for training |
| Synthetic benchmark `threadmind-bench-v1` | 200 (40 per category) | held-out comparison of baseline vs ThreadMind (results above) | `data/benchmarks/threadmind_bench_v1.jsonl` | **no** |
| Independent validation set ThreadMind-Val v1 | 200 (40 per category) | frozen before any new training data, for a future three-model comparison. **No model has been evaluated on it yet** | local only: its rows are git-ignored and not in the public demo | **no** |

- **Disjoint inputs:**
  - The benchmark and the validation set use their own topics, record wording and instruction templates. No topic, prompt or record text is shared with training.
  - Benchmark gold answers still share sentence templates with training: 37.1% of gold sentence skeletons. The validation set has 35.7%.
- **Synthetic results only.** All results (the 200-example and 20-example evaluations, and AutoScientist's win rate) are measured on synthetic, template-generated data with one greedy run per model. They **must not be presented as real-world research performance**.
- **Development use of the benchmark:** the benchmark was used for the remaining-error analysis, so for any future model the frozen validation set is the untouched test.

## Run the app locally
```powershell
# 1. API (from the repository root)
pip install fastapi uvicorn pydantic jsonschema pyyaml
python -m uvicorn threadmind_api.main:app --app-dir app/backend --host 127.0.0.1 --port 8000

# 2. Frontend (second terminal)
cd app/frontend
npm install
npm run dev          # http://127.0.0.1:5173  (proxies /api to :8000)
```
Tests: `python -m pytest -q` (repository root) and `npm test` (in `app/frontend`).

## Public demo deployment
Deployed on 2026-12-10 at https://main.dlo4jqk5zjy0t.amplifyapp.com. Deployment details and acceptance-test results are in [docs/DEPLOYMENT_REPORT.md](docs/DEPLOYMENT_REPORT.md).

![ThreadMind public demo AWS architecture](docs/architecture/threadmind-demo-architecture.png)

The editable diagram is [docs/architecture/threadmind-demo-architecture.drawio](docs/architecture/threadmind-demo-architecture.drawio). For the end-to-end architecture, including the proposed live-inference design (not deployed), see [docs/THREADMIND_ARCHITECTURE.md](docs/THREADMIND_ARCHITECTURE.md).

- **Hosting:** AWS Amplify Hosting (static Vite build) plus an API Gateway HTTP API and Lambda (FastAPI via Mangum), in one CDK stack `threadmind-demo` in `infra/` (us-east-1).
- **Public demo mode** (`THREADMIND_PUBLIC=1`) serves recorded artifacts only:
  - no inference (analyze returns 503);
  - no training rows, only statistics; benchmark rows are browsable;
  - no validation rows, only metadata;
  - a document whitelist;
  - a 1 MB body limit, CORS limited to the Amplify origin, generic errors, no API docs.
- **Guides:** [docs/THREADMIND_DEPLOYMENT.md](docs/THREADMIND_DEPLOYMENT.md) (resources, commands, cleanup) and [reports/THREADMIND_SECURITY_VERIFICATION.md](reports/THREADMIND_SECURITY_VERIFICATION.md).
- **Build the Lambda bundle:** `python scripts/build_lambda_bundle.py`. It traces the files the app reads, copies an allowlist, verifies identical responses and runs the secret scan.
- **Secret scan:** `python scripts/secret_scan.py --git origin/main` or `--dir <bundle>`.
- **Cleanup:** `cd infra; npx cdk destroy threadmind-demo`.

## Repository layout
| Path | Contents |
|---|---|
| `src/threadmind/` | schemas, dataset generators, validators, evaluation metrics, Adaption client |
| `scripts/` | dataset build/validation, Adaption workflow, Kaggle evaluation, scoring |
| `data/` | seed, training v1, held-out benchmark v1 (synthetic) |
| `config/` | Blueprint, AutoScientist and evaluation configuration |
| `reports/` | validation, usage log, evaluation results and reports |
| `app/backend/` | FastAPI API (`threadmind_api`) |
| `app/frontend/` | React + Vite + Tailwind + React Flow + Recharts UI |
| `docs/` | integration notes, plans, guides, screenshots |

More: [frontend guide](docs/THREADMIND_FRONTEND_GUIDE.md) · [API spec](docs/THREADMIND_API_SPEC.md) ·
[200-example report](reports/THREADMIND_200_EXAMPLE_EVALUATION_REPORT.md) · [remaining errors](reports/THREADMIND_REMAINING_ERROR_ANALYSIS.md) ·
[repository audit](reports/THREADMIND_REPOSITORY_AUDIT.md) · [enhancement proposal](docs/THREADMIND_ENHANCEMENT_PROPOSAL.md) ·
[validation plan](docs/THREADMIND_INDEPENDENT_VALIDATION_PLAN.md) · [release checklist](docs/THREADMIND_RELEASE_CHECKLIST.md) ·
[20-example report (historical)](reports/THREADMIND_20_EXAMPLE_EVALUATION_REPORT.md) · [Adaption integration](docs/ADAPTION_INTEGRATION.md)

QA scripts (both servers running): `python scripts/app_screenshots.py` (all pages, desktop and mobile) and
`python scripts/verify_app_metrics.py` (checks the rendered 200-example table against `reports/*_results.json`).
Error analysis: `python scripts/analyze_remaining_errors.py` (local, read-only).

Validation set: `python scripts/evaluate_validation.py --check-config` confirms the inference settings match the
benchmark runs. Training and upload scripts refuse held-out rows (`src/threadmind/dataset/guards.py`).

> **Kept private.** The ThreadMind-Val v1 dataset, its generator and its check script are kept private together. The
> generator is deterministic and could rebuild the held-out rows, so it stays private with them. As a result,
> `python scripts/build_validation_set.py --check` (hash, 26 quality and independence gates, byte-identical rebuild) is
> not available in this public repository. Only non-sensitive metadata and integrity information is published:
> [`data/validation/MANIFEST.json`](data/validation/MANIFEST.json) (row and category counts, sha256),
> [`threadmind_val_v1.jsonl.sha256`](data/validation/threadmind_val_v1.jsonl.sha256), the
> [dataset card](docs/THREADMIND_VAL_V1_DATASET_CARD.md) and the
> [independence audit](reports/THREADMIND_VAL_V1_INDEPENDENCE_AUDIT.md).

## License
The ThreadMind **source code** is licensed under the **[Apache License 2.0](LICENSE)** (SPDX: `Apache-2.0`). That covers `src/`, `scripts/`, `tests/`, `config/`, the frontend (`app/frontend/`), the backend (`app/backend/`), the infrastructure (`infra/`) and the project documentation. Copyright 2026 Dineshraj Dhanapathy; see [NOTICE](NOTICE). The same identifier is declared in `pyproject.toml`, `app/frontend/package.json` and `infra/package.json`.

**Scope and exclusions** (full list of files in [docs/LICENSING.md](docs/LICENSING.md)):
- **Third-party generated content is not licensed by this repository.** The Apache-2.0 license does not grant rights to content generated by third-party services.
  - The Adaption **Invent**, **Adaptive Data (Adapt)** and **Expand** downloads and the rows derived from them are **excluded** from the Apache-2.0 grant until the output terms that apply to them have been verified. These are `data/raw/invent/`, `data/processed/invent_v0.1/`, `data/processed/adapted_v0.1/` and `data/training/candidates_adapted_same_prompt.jsonl`.
  - None of these rows is used in training, the benchmark or the validation set.
- **Dataset licensing is pending.** No license has yet been chosen or granted for the project-generated datasets, which stay pending until approved:
  - the 1,020-row training set and its generator outputs;
  - the 200-example synthetic benchmark;
  - the related review files;
  - `data/training/uploaded/6e630b74-c294-474e-a5ee-6dcec19a1eb0.jsonl`, Adaption's export of our original training upload. Its `original_*` columns are our 1,020 original rows and its `enhanced_*` columns are `null`, so it contains no Adaption-generated text. It is excluded from the Apache-2.0 source-code license only because the training-dataset license is pending, which does not imply that Adaption owns the original dataset.
- **The frozen validation set ThreadMind-Val v1 is private.** It is not part of this repository, the public demo or any release, and is excluded from public distribution. Only its manifest (counts and hashes) is shared.
- **The LoRA adapter and model weights are not distributed here.** Their release and licensing are pending.

Third-party components keep their own licenses:
- **Base model:** `Qwen/Qwen3.5-4B` is Apache-2.0 (Qwen team, Copyright 2026 Alibaba Cloud, per its Hugging Face license file). The ThreadMind LoRA adapter was fine-tuned from it. Neither the adapter nor the base weights are distributed in this repository.
- **Python dependencies:** fastapi, pydantic, mangum, jsonschema, starlette and others are MIT, BSD-3-Clause or PSF-2.0. Their license files are kept in the Lambda bundle.
- **Frontend dependencies:** React, React Flow, Recharts and others are MIT, ISC or BSD-3-Clause. Their license comments are kept in the production build.
