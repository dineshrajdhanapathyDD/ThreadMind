# ThreadMind API specification

FastAPI app `app/backend/threadmind_api` (`main.py`, schemas in `schemas.py`). OpenAPI docs at `/docs` when running.
Run: `python -m uvicorn threadmind_api.main:app --app-dir app/backend --port 8000`.

The API reads existing project files only; it never writes datasets, calls Adaption, Kaggle or AWS, or holds credentials.
Live inference is **not configured**: no inference backend is registered (`INFERENCE = None`).

## Endpoints
| Method | Path | Purpose | Notes |
|---|---|---|---|
| GET | `/api/health` | status, `inference_backend` (`configured`/`not_configured`), mode | |
| GET | `/api/snapshot` | everything the UI shows; adds `milestones` (status `completed`/`planned`/`pending`) | built from `reports/`, `data/`, checkpoint metadata |
| GET | `/api/evaluation/metrics` | stages smoke/short/full, runs, quota, errors, caveats; added (cycle 2, additive): `default_stage`, `full_error_counts`, `remaining_errors` (from `reports/eval/remaining_errors_full.json`), `methodology`, `limitations` | a model without results returns `{"available": false}`; earlier keys unchanged |
| GET | `/api/models` | base model, adapter, training, compatibility | `weights_identity_verified: false` |
| GET | `/api/datasets` | dataset summaries with sha256 and validation | |
| GET | `/api/datasets/{key}/rows` | paged rows; `offset`, `limit` (≤100), `category`, `domain`, `q` | keys: `train_v1`, `bench_v1`, `seed_v0_1`, `gen_v0_2` |
| POST | `/api/datasets/validate` | validate uploaded JSON/JSONL text in memory | body `{content, filename?}`; nothing saved |
| GET | `/api/demo/examples` | the 20 short-stage examples | |
| GET | `/api/demo/examples/{id}` | records, gold, recorded baseline/ThreadMind outputs, paired analysis | `recorded.*.source` names the outputs file |
| POST | `/api/research/validate` | validate records and/or a reconstruction | |
| POST | `/api/research/analyze` | start an analysis job | **503** while no backend is configured |
| GET | `/api/research/jobs/{job_id}` | job status | 404 unknown |
| GET | `/api/research/results/{job_id}` | job result | 404 unknown, 409 not finished |
| GET | `/api/reports` | downloadable documents | |
| GET | `/api/reports/{key}` | document as Markdown attachment | `evaluation-200`, `remaining-errors`, `repository-audit`, `evaluation-20`, `preflight-200`, `enhancement-proposal`, `validation-plan`, `release-checklist`, `kaggle-readiness`, `usage-log`, `project-status`, `dataset-card`, `model-card`, `reproducibility` |

## Schemas
```text
ResearchRecord   { id: str (^[A-Za-z0-9][A-Za-z0-9._:-]{0,63}$), text: str (10..8000),
                   title?: str, record_type?: str, year?: int (1800..2100), synthetic?: bool }
ValidateRequest  { records?: object[], reconstruction?: object }
ValidateResponse { valid: bool, record_count: int, issues: Issue[], reconstruction_checked: bool }
Issue            { level: "error"|"warning", code: str, message: str }
AnalyzeRequest   { records: ResearchRecord[3..6], model: "baseline"|"threadmind" }
JobStatus        { job_id, status: "queued"|"running"|"succeeded"|"failed", model, created_at, error? }
JobResult        { job_id, model, reconstruction: object, generated_live: true }
DatasetValidateRequest { content: str (≤20 MB), filename?: str }
```
Reconstruction objects follow `src/threadmind/schemas/output_schema.json`.

Validation codes: `record_count`, `record_field`, `duplicate_id`, `citation_marker` (warning), `unknown_reference`
(warning), `schema`, `invalid_source_id`, `empty`. Dataset validation reuses `threadmind.validation.checks`.

## Enabling inference (future)
Implement `InferenceBackend.analyze(records, model) -> reconstruction` (e.g. a GPU worker loading
`Qwen/Qwen3.5-4B@851bf6e8` + the ThreadMind adapter with `scripts/run_inference.py` settings) and assign it to
`INFERENCE`. Jobs are kept in memory; a production version needs a queue and persistent storage.

## Tests
`tests/test_api.py` (18 tests): health, verified counts, 200-example metrics equal to `reports/threadmind_results.json`, default stage and methodology, remaining errors equal to the analysis file, future work not marked completed, new documents downloadable, record and
reconstruction validation, 503 analyze, job 404s, dataset paging/filters, in-memory upload validation, demo provenance,
document downloads.
