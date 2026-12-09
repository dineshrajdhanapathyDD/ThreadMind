# ThreadMind 200-example evaluation report (TEMPLATE, not filled)

> Fill only from `reports/baseline_results.json`, `reports/threadmind_results.json`,
> `reports/model_comparison.json` and `reports/eval/paired_full.json`, produced by
> `evaluate_model.py --stage full`, `compare_baseline.py --stage full` and `paired_analysis.py --stage full`.
> Leave `not run` where a value does not exist. Synthetic benchmark; not validation on real research.

## 1. Execution
| | Baseline | Trained adapter |
|---|---|---|
| Kernel | `threadmind-eval-baseline-full` v__ | `threadmind-eval-trained-full` v__ |
| Datasets | eval inputs v2 | eval inputs v2 + adapter v1 |
| Example IDs | TM-BENCH-0001–0200 | same |
| Benchmark sha256 | `c8ec0b65…c32d` | same |
| run_inference.py sha256 | `ebf7c2a3…f670` | same |
| Config / libraries | | |
| Outputs sha256 | | |
| GPU hours used | | |

## 2. Adapter compatibility caveat
Adapter metadata names `togethercomputer/Qwen3.5-4B`; inference uses `Qwen/Qwen3.5-4B@851bf6e8…`. Base-weight identity unproven.

## 3. Overall metrics
| Metric | Baseline | Trained | Difference | Better is |
|---|---|---|---|---|
| JSON parse success | | | | higher |
| Strict JSON validity | | | | higher |
| Schema validity | | | | higher |
| Relationship macro-F1 / precision / recall | | | | higher |
| Claim precision / recall / F1 | | | | higher |
| Evidence attribution precision / recall | | | | higher |
| Evidence status accuracy (matched) | | | | higher |
| Contradiction detection F1 (example / pair) | | | | higher |
| Unsupported claim rate | | | | lower |
| Invalid source ID rate | | | | lower |
| Confidence accuracy | | | | higher |
| Mean s per example / tokens per s / output tokens | | | | - |

## 4. Per-category (40 each) and per-label tables
## 5. Improvements and regressions
## 6. Failure analysis (example IDs; recurrence of the TM-BENCH-0081 critique-target error type)
## 7. Limitations (synthetic templates, shared gold sentence templates (37% of gold sentence skeletons occur in training), single greedy run, base-model caveat)
