# ThreadMind frontend guide

`app/frontend/` · React 18, TypeScript, Vite 6, Tailwind CSS 4, React Router 6, React Flow (`@xyflow/react` 12),
Recharts 2, Lucide icons. Tests: Vitest + Testing Library (jsdom).

## Principles
- **Verified data only.** Every number comes from `GET /api/snapshot`, which reads project artifacts. The frontend
  holds no metrics of its own.
- **Demo mode is explicit.** Model outputs are recorded Kaggle outputs (20-example stage) and are labelled
  "Demo mode · recorded output". Reference answers and user imports have their own labels. Exports carry
  `generated_live: false`.
- **No substitution across stages.** If a stage has no ThreadMind results (currently the 200-example stage), the UI shows
  "not available" and never falls back to 20-example numbers.
- **Caveats travel with results.** The base-model identity, synthetic-data and template-overlap caveats appear on the
  Overview, Model Studio, Evaluation Center and Reports pages.
- No credentials or model files in frontend code.

## Pages
| Route | Page | Data |
|---|---|---|
| `/` | Overview | stats, project milestones (completed / planned / pending), 200-example metrics (current) and 20-example (historical), experiment history, activity |
| `/adaption` | Adaption Lab | Adaptive Data history and quality, AutoScientist run, training curves, credit ledger |
| `/datasets` | Dataset Explorer | `/api/datasets`, paged rows with filters/search, in-memory upload validation |
| `/models` | Model Studio | base model, adapter metadata, training config, compatibility checks |
| `/research` | Research Intelligence | paste/upload records → parse → validate → analyze (503 while no backend); recorded results |
| `/graph` | Knowledge Graph | React Flow: search, relationship filters, contradiction highlight, details panel, reset layout |
| `/evidence` | Evidence Explorer | claims by status, invalid-source flags, differences from the benchmark reference |
| `/evaluation` | Evaluation Center | opens on the 200-example evaluation (`evaluation.default_stage`); synthetic-benchmark label; baseline vs ThreadMind cards with improvement indicators; all metrics table; charts; categories; remaining errors; methodology; limitations; runtime. 20- and 5-example stages are selectable and labelled historical; the per-example table is shown for the 20-example stage only |
| `/reports` | Reports & Releases | 200-example report card (summary, error analysis, limitations, identity and template caveats, reproducibility), reconstruction export, document downloads incl. audit, error analysis, enhancement proposal, validation plan and release checklist, release status |
| `/timeline` | Project Timeline | dated steps from logs; planned and pending steps undated |
| `/settings` | Settings | API and inference status, external services |

## Structure
```
src/
  App.tsx, main.tsx, state.tsx        routes, app state (snapshot, health, current analysis)
  types.ts                            shared types
  lib/api.ts                          typed API client (clear error when the API is down)
  lib/parse.ts                        input parsing (JSON array/object, dataset row, JSONL) and invalid-ID check
  lib/graph.ts                        records + reconstruction → React Flow nodes/edges, layout, contradiction pairs
  lib/format.ts                       metric list, formatting, Markdown export
  components/                         Layout (sidebar + mobile drawer), ui primitives, KnowledgeGraph,
                                      Reconstruction, MetricTable, charts, AnalysisPicker
  pages/                              one file per route
  test/                               fixtures, lib tests, component tests, Evaluation Center test
```

## Current analysis
`state.tsx` keeps one `Analysis` (records + reconstruction + source label) shared by Research Intelligence, Knowledge
Graph, Evidence Explorer and Reports. It starts on TM-BENCH-0081 (ThreadMind recorded output) and can be switched
with the example/output picker or by importing a reconstruction.

## Commands
```powershell
cd app/frontend
npm install
npm run dev      # http://127.0.0.1:5173, /api proxied to http://127.0.0.1:8000
npm test         # 21 tests
npm run build    # tsc + vite build → dist/
python ..\..\scripts\app_screenshots.py    # all 11 pages, desktop + mobile, to docs/screenshots (both servers running)
python ..\..\scripts\verify_app_metrics.py # rendered 200-example table vs reports/*_results.json
```

## Screenshots
| | |
|---|---|
| ![](screenshots/01-overview.png) | ![](screenshots/02-adaption-lab.png) |
| ![](screenshots/03-dataset-explorer.png) | ![](screenshots/04-model-studio.png) |
| ![](screenshots/05-research-intelligence.png) | ![](screenshots/06-knowledge-graph.png) |
| ![](screenshots/07-evidence-explorer.png) | ![](screenshots/08-evaluation-center-200.png) |
| ![](screenshots/09-reports-releases.png) | ![](screenshots/10-project-timeline.png) |
| ![](screenshots/11-settings.png) | ![](screenshots/08-evaluation-center-20-historical.png) |

Mobile (390 px) versions of every page are saved as `*-mobile.png`.
