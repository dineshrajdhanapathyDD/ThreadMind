# ThreadMind public demo: security verification (pre-deployment)

Date 2026-12-09. Tool: `scripts/secret_scan.py` (read-only; matches are masked, never printed). Raw results are in `reports/security/*.json`.

## 1. Public GitHub repository `dineshrajdhanapathyDD/ThreadMind`
**Scope:** the published tree, `origin/main` = local `HEAD` `e9662e1`. There is 1 commit, so the history equals the tree. 495 files, 49.3 MB.

| Check | Result |
|---|---|
| AWS access keys, secret keys, private key blocks, GitHub/HF/OpenAI/Slack tokens, Kaggle `key` JSON, bearer tokens, `ADAPTION_API_KEY=`/`KAGGLE_KEY=`/`HF_TOKEN=` with a value | **0 found** |
| Credential files (`.env`, `kaggle.json`, `credentials`, `*.pem`, `*.key`, `adaption_probe.json`, `adaption_connection.json`) | **0 committed**. `.env.example` has empty values only. The local `.env` exists and is git-ignored, never committed |
| Weights / archives (`*.safetensors`, `*.tgz`, `*.bin`, checkpoints) | 0 committed (`models/checkpoints/` is git-ignored) |
| AWS account ID | 1 occurrence: `docs/EVALUATION_COMPUTE_PLAN.md` line 16 |
| Local paths | a Windows user-profile path in `docs/ADAPTION_INTEGRATION.md` line 12; WSL mount paths in 7 `scripts/wsl_*.sh` and `reports/KAGGLE_READINESS_REPORT.md` |
| Data already public in the repo | train v1, bench v1, seed, gen v2, Adaption raw/adapted/invented downloads, review CSVs, internal reports |

**No exposed secrets were found.**

**Recommended remediation** (not done, because it changes the public repo and needs your approval):
1. **Low:** remove the account ID from `docs/EVALUATION_COMPUTE_PLAN.md`, and the local user-profile / WSL mount paths, in a normal commit (done in `2240ea6`). An account ID is not a secret, but it is better left out of public docs.
2. **Decision:** the training data and Adaption downloads are already public. If they should not be, make the repo private or remove `data/` and rewrite history. Removing files in a new commit leaves them in the history.
3. **Done locally:** `.gitignore` now excludes `data/validation/*.jsonl`. A future `git add .` cannot publish the frozen validation rows; `MANIFEST.json` and the `.sha256` file stay trackable. It also excludes `infra/node_modules`, `infra/cdk.out` and `infra/dist`; `build/` was already ignored.

## 2. Lambda bundle `build/lambda` (`scripts/build_lambda_bundle.py`)
- **Size:** 544 files, 14.4 MB.
  - 72 are project files (3.6 MB): backend code, the `threadmind` modules it imports, the traced data files and the entry point.
  - The other 472 are pinned dependency wheels for Linux arm64 / CPython 3.13: fastapi 0.139.2, pydantic 2.12.5, mangum 0.22.0, jsonschema 4.24.1 and their dependencies.
- **Allowlist by tracing:** an audit hook records every file the app opens while serving all 44 public endpoint responses, and only those files are copied.
- **Training rows left out:** train v1, seed and gen v2 are opened only to compute their hashes. They are excluded, and their hashes come from `data/public_hashes.json`.
- **Isolated check:** the 72 project files were copied alone and served all 44 endpoints with **byte-identical** responses to the repo.

| Check | Result |
|---|---|
| Secret patterns, credential files | 0 high, 0 medium |
| Adapter weights / tokenizer / archives | none (only `adapter_config.json` and `trainer_state.json`, 30 kB of metadata) |
| Validation rows | none (only `data/validation/MANIFEST.json`) |
| Training rows (train v1, seed, gen v2) | none |
| `.env`, `kaggle.json`, `reports/adaption_*`, Kaggle downloads, archives | none |

## 3. Frontend
| Target | Result |
|---|---|
| `app/frontend/src` | 0 high, 0 medium |
| Production bundle `dist/` (4 files, 0.9 MB, no source maps) | 0 high, 0 medium. No `uvicorn` hint, no `process.env`, no API keys. The text `127.0.0.1` / `app/backend` appears only in the local-development branch of the Settings page, which public mode does not show |
| Scanner false positive found and fixed | React's minified `password:!0,email:!0,…` input-type table matched the generic `PASSWORD=` rule. The rule now needs a credential-shaped value (letters and digits, 12+). A probe proved it still flags a fake `ADAPTION_API_KEY=…`, an `AKIA…` key and a private-key block |

## 4. API behaviour in public mode (`tests/test_public_mode.py`, 12 tests, plus the Lambda handler with real HTTP API v2 events)
| Control | Verified |
|---|---|
| CORS | only the configured `https://` origin gets `Access-Control-Allow-Origin`. `http://`, wildcard, localhost and other origins get none; a preflight from another origin returns 400; no credentials header. API Gateway CORS is also limited to the Amplify origin |
| Body limit | 1 MB + 10 bytes returns 413, with or without `Content-Length` |
| Generic errors | an unhandled exception returns `{"detail":"Internal error. The public demo could not complete this request."}`, with no exception type or traceback. The frontend also replaces any 5xx detail with a generic message |
| Debug surface | `/docs`, `/redoc`, `/openapi.json` return 404; FastAPI `debug=False` |
| No inference | `/api/research/analyze` returns 503 with the public notice. `INFERENCE = None`; there is no code path to a model, and the Lambda role allows only log writes, so it cannot call Bedrock, SageMaker, S3, Adaption or Kaggle |
| Training rows | `train_v1`, `seed_v0_1`, `gen_v0_2` rows return 403; `val_v1` rows return 404 (never packaged); `bench_v1` rows are served |
| Internal documents | `kaggle-readiness`, `usage-log`, `project-status`, `repository-audit` are not listed and return 404 |
| Paths and account info in responses | none in any public response (snapshot, models, datasets, metrics, every listed document) |
| Health | returns only status, inference_backend and mode; no environment variables |
| Path traversal | no static file serving; document and dataset keys map to fixed dictionaries |
| Throttling | HTTP API stage 20 rps / burst 40. Lambda concurrency is capped by the account quota of 10 (a reservation is impossible below a quota of 105) |

## 5. Browser checks (production build in public mode, via `vite preview`)
- All 11 pages render on desktop (1440 px) and mobile (390 px): 23 screenshots in `docs/screenshots/public-preview/`.
- **Console errors:** only the 2 expected 503s from deliberately pressing Analyze, once on desktop and once on mobile.
- **Bug found and fixed:** the Dataset Explorer requested training rows before the snapshot had loaded, which produced 403s.
- **Metrics:** `verify_app_metrics.py` on the production build shows 15 of 15 rows of the 200-example table equal `reports/*_results.json`.

## 6. Update 2026-12-10 (before deployment approval)
- **Redaction commit:** `2240ea6`, local and **not pushed**. It removes the account ID from `docs/EVALUATION_COMPUTE_PLAN.md` and the user path from `docs/ADAPTION_INTEGRATION.md`. The 7 WSL scripts and the Kaggle report now derive the repository root.
  - It is a normal commit, so the history is not rewritten. The old values remain visible in commit `e9662e1` on GitHub.
  - Only the redactions were staged; unrelated working-tree edits stay uncommitted.
  - Scan of `HEAD`: 0 high, 0 medium. The rewritten `wsl_kaggle_step.sh quota` was run and works.
- **Unchanged until you decide:** training data and Adaption downloads. `data/validation/` is still untracked, and `.gitignore` blocks `data/validation/*.jsonl`.
- **Rescanned:** frontend `src` and `dist`, `infra/`, Lambda bundle: 0 findings. Neither `infra/` source nor `cdk.json` contains the account ID or the alert email; both come from the credentials and from `-c alertEmail=` at run time.
- **New controls:**
  - budget (alert only);
  - 4 alarms to SNS email;
  - access-log `integrationError`;
  - at most 4 frontend requests in flight;
  - GET retry on 429 or network error;
  - no preflight on GETs;
  - gzip;
  - public row page size ≤ 20.
- See `docs/THREADMIND_DEPLOYMENT_RISKS_AND_COSTS.md`.
