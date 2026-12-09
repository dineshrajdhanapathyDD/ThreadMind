# ThreadMind repository audit (post 200-example evaluation)

Date: 2026-12-09. Read-only audit done before any change in this enhancement cycle.

## 1. What exists

| Area | Location | State |
|---|---|---|
| Training data | `data/training/threadmind_train_v1.jsonl` (1,020 rows = 100 seed + 920 generator v2) | frozen; uploaded raw to Adaption (dataset `6e630b74…`) |
| Held-out benchmark | `data/benchmarks/threadmind_bench_v1.jsonl` (200 rows, 40 per category), sha256 `c8ec0b65…c32d` | frozen; never uploaded to Adaption |
| Generators | `src/threadmind/dataset/generator_v2.py` (training), `generator_bench.py` + `benchmark_topics.py` (benchmark) | the benchmark uses its own topics **and its own record phrasing templates** |
| Metrics | `src/threadmind/evaluation/metrics.py` | one module for every stage and both models |
| Adapter | `models/checkpoints/dc3d7dda…` (AutoScientist run `dc3d7dda`), weights sha256 `a6d98211…cd0f7` | reference model; declares base `togethercomputer/Qwen3.5-4B` |
| Evaluation outputs | `reports/eval/{baseline,threadmind}_{smoke,short,full}_*`, `reports/{baseline,threadmind}_results.json`, `reports/eval/paired_{short,full}.json` | all three stages scored for both models |
| Reports | `reports/THREADMIND_20_EXAMPLE_EVALUATION_REPORT.md`, `reports/THREADMIND_200_EXAMPLE_EVALUATION_REPORT.md`, pre-flight, Kaggle readiness, usage log | 200-example report written 2026-12-09 |
| Adaption integration | `src/threadmind/adaption_client.py`, `adaption_workflow.py`, `scripts/{invent_dataset,adapt_dataset,upload_*,train_autoscientist,credit_balance}.py`, `docs/ADAPTION_INTEGRATION.md` | SDK `adaption` 0.20.0; 20 credits used; last verified balance 1,530 |
| Backend | `app/backend/threadmind_api/` (FastAPI) | read-only over artifacts; `/api/research/analyze` returns 503 (no inference backend) |
| Frontend | `app/frontend/` (Vite, React 18, Tailwind 4, React Flow, Recharts) | 11 pages; demo mode |
| Tests | `tests/` (62 Python), `app/frontend/src/test/` (18 Vitest) | all passing before this cycle |

## 2. Evaluation Center data path
`EvaluationCenter.tsx` → `GET /api/snapshot` → `snapshot.evaluation_section()` → `stage_results(stage)`.
- Full stage reads `reports/{label}_results.json`. Short and smoke read `reports/eval/{label}_{stage}_results.json`.
- Runtime is computed from `reports/eval/{label}_{stage}_outputs.jsonl`.
- Error counts and failure examples come only from `paired_short.json` plus a hard-coded list of 20-example failures. `paired_full.json` is not used yet.
- The default stage in the UI is `short` (20 examples).

## 3. Metric check (API vs scored files)
All 17 metrics for both models at the full stage were compared programmatically: `snapshot.stage_results("full")` against `reports/{label}_results.json`. Result: **0 mismatches**. The API values also match `reports/THREADMIND_200_EXAMPLE_EVALUATION_REPORT.md` section 3. Runtime: baseline 61.4 s / 15.76 tok/s / 960.8 tokens; ThreadMind 53.4 s / 11.49 tok/s / 610.1 tokens. Same as the report.

Naming inconsistency found: the UI label "Evidence attribution recall" is the metric `evidence_attribution_accuracy`, which the report calls "attribution accuracy". The metric is the share of gold claims whose source set is found, so it is a recall-type measure. The UI label will name both.

## 4. API contract (to preserve)
Existing endpoints:
- `GET /api/health`, `/api/snapshot`, `/api/evaluation/metrics`, `/api/models`, `/api/datasets`
- `GET /api/datasets/{key}/rows`, `POST /api/datasets/validate`
- `GET /api/demo/examples`, `/api/demo/examples/{id}`
- `POST /api/research/validate`, `POST /api/research/analyze`
- `GET /api/research/jobs/{id}`, `/api/research/results/{id}`
- `GET /api/reports`, `/api/reports/{key}`

Plan: add fields only (no renames, no removals). Existing keys keep their meaning.

## 5. Findings that shape this cycle
1. **Stale UI copy:** the Overview still says ThreadMind 200-example results are "not shown until scored". The Release card says release is "blocked until the 200-example comparison is complete".
2. **Benchmark phrasing:** the benchmark's record phrasing differs from training by design. For example, failed replications open with "Re-running P00x under its original conditions" in the benchmark, and with "A replication attempt of" or "Repeating the protocol of" in training. Critiques open with "Reviewing P00x, this commentary points out" / "Objection raised against" in the benchmark, and with "A methodological commentary on" / "This critique of" / "Commenting on" in training. Caveats use "Caveat given by the authors:" in the benchmark and "limitation …" wording in training. The remaining errors cluster on these held-out phrasings (see the error analysis).
3. **Gold evidence-status rule** (`generator_v2.build_completion`, same rule in `generator_bench`): a single-source claim is `uncertain` if its record has ≤2 runs or is the target of a critique; otherwise `supported`. A failed replication by itself does not lower either study.
4. **No independent validation set exists.** Benchmark v1 is the only held-out data. Reusing it to choose enhancement data would make it a development set.
5. **Caveats present and kept:** base-model identity (`togethercomputer/Qwen3.5-4B` vs `Qwen/Qwen3.5-4B@851bf6e8`) and the 37.1% gold sentence-skeleton overlap. Both appear in the snapshot, UI and reports.
