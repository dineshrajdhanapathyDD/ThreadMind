# Evaluation compute plan: AWS cost estimate and Kaggle free-GPU alternative

Prepared 2026-12-07. **Nothing has been created.** Both options run the same scripts
(`scripts/run_inference.py`, then `scripts/evaluate_model.py` and `scripts/compare_baseline.py` locally).
Whichever platform is chosen, the baseline and ThreadMind runs must both use it with the same config file.

## Workload
- 3 stages, each for baseline and ThreadMind: smoke 5, short 20, full 200 examples (450 generations in total).
- Greedy, batch 1, up to 2,048 new tokens. Benchmark gold answers are a median of 2,116 and at most 3,460 characters (roughly 700 and 1,150 tokens, estimated at 3 chars/token).
- Model `Qwen/Qwen3.5-4B` (about 9.3 GB of bf16 weights) plus a LoRA adapter (a few tens of MB, size confirmed after download).

**Speed is the main unknown.** Decoding a 4B model at batch 1 on one GPU is limited by memory bandwidth.
My estimate is 15-30 tokens/s on an L4 (unmerged LoRA adds overhead), so 30-100 s per example. The smoke stage
records `seconds` per example in `reports/eval/*_outputs.jsonl`; the estimate is replaced by measured numbers after it.

## Option A: AWS SageMaker training job (used as a batch job), us-east-1, account 466742534146

Quota (checked 2026-12-07): 1 × `ml.g6.2xlarge` for training jobs. EC2 G/VT on-demand quota is 0, so plain EC2 is not an option.

### Verified unit prices (AWS Price List API, read 2026-12-07)
| Item | Usage type | Price |
|---|---|---|
| `ml.g6.2xlarge` training (1 × L4 24 GB, 8 vCPU, 32 GiB) | `USE1-Train:ml.g6.2xlarge` | $1.222 per hour |
| Training job ML storage (EBS volume) | `USE1-Train:VolumeUsage.gp2` | $0.14 per GB-month |
| S3 Standard storage | `TimedStorage-ByteHrs` | $0.023 per GB-month (first 50 TB) |
| S3 PUT/LIST | `Requests-Tier1` | $0.005 per 1,000 |
| S3 GET | `Requests-Tier2` | $0.004 per 10,000 |
| CloudWatch Logs ingestion | `USE1-DataProcessing-Bytes` | $0.50 per GB |
| CloudWatch Logs storage | `USE1-TimedStorage-ByteHrs` | $0.03 per GB-month |

No charge expected for: the AWS-provided PyTorch/Hugging Face container image (no ECR repo of our own), inbound data
(model download from Hugging Face to the instance), the IAM role.

### AWS estimate (labelled estimate, not a quote)
| Stage | Instance time (both models, incl. ~10 min start-up and model download per job) | Compute |
|---|---|---|
| Smoke (5 + 5) | 0.3-0.6 h | $0.37-$0.73 |
| Short (20 + 20) | 0.6-1.4 h | $0.73-$1.71 |
| Full (200 + 200) | 3.5-11.5 h | $4.28-$14.05 |
| **Total compute** | **4.4-13.5 h** | **$5.38-$16.50** |

Other charges: 50 GB job volume for ~13 h ≈ $0.01; S3 (adapter + outputs < 0.2 GB for a month, < 1,000 requests) < $0.01;
CloudWatch Logs (< 50 MB) < $0.03. **Total estimate: about $5.50-$16.60.** Each job gets `max_runtime` caps
(smoke 1 h, short 2 h, full 8 h per model) so a hung job cannot run up the bill; the worst case with caps is
(1+2+8) h × 2 jobs-per-stage ≈ 22 h ≈ $27.

Infrastructure (only after approval): CDK TypeScript stack `threadmind-eval-*` with a private, encrypted S3 bucket
(public access blocked), one least-privilege SageMaker execution role (that bucket + its own log group), log group with
7-day retention; tags `Project=threadmind`, `Environment=eval`, `Owner=dines`, `ManagedBy=cdk`. Show `cdk diff` first.
No endpoint. Teardown: copy results locally, `cdk destroy`, then confirm bucket/role/log group are gone.
Actual charges are read from Cost Explorer afterwards (can lag up to 24 h) and logged as "AWS actual".

## Option B: Kaggle free GPU notebook

**Not verified on your account.** The limits below are my understanding of Kaggle's current free tier; check them in
your Kaggle settings before relying on them:
- GPU options T4 ×2 (16 GB each) or P100 (16 GB); a weekly GPU-hour quota (about 30 h) and a maximum of 12 h per session.
- Phone verification is required to enable GPUs and internet access.

Implications:
- T4 has no fast bfloat16, so use `config/evaluation_kaggle.yaml` (float16) **for both models**. Results are then
  comparable with each other but not with any AWS bf16 run.
- 4B fp16 (about 9.3 GB) fits in 16 GB on one T4. T4 is slower than L4; my estimate is 10-20 tokens/s → the full stage may take
  6-16 h per model. Run baseline and ThreadMind in **separate sessions** and stage-by-stage, so each stays under 12 h.
  `run_inference.py` flushes after each example; if a session ends early, the partial outputs file is still usable for
  the smoke/short stages but the full stage must be rerun to completion.
- Cost: $0. Trade-off: slower, quota-limited, and a private dataset upload is needed.

Steps:
1. Create a **private** Kaggle dataset `threadmind-eval-inputs` with: `data/benchmarks/threadmind_bench_v1.jsonl`,
   `config/evaluation_kaggle.yaml`, `scripts/run_inference.py`, and the extracted adapter folder. Keep it private;
   it is not the release.
2. New notebook → Accelerator GPU T4, Internet on → add the dataset.
3. `pip install -q "transformers>=4.57" peft accelerate pyyaml` (pin the versions you get and record them; they are saved in the meta file).
4. Copy the files into a working directory with the same layout (`data/benchmarks/…`, `config/…`, `scripts/…`), then:
   `python scripts/run_inference.py --label baseline --stage smoke --config config/evaluation_kaggle.yaml`
   `python scripts/run_inference.py --label threadmind --adapter-dir <adapter> --stage smoke --config config/evaluation_kaggle.yaml`
5. Download `reports/eval/*` from the notebook output and run `evaluate_model.py` and `compare_baseline.py` locally.

## Recommendation
Run the **smoke stage on Kaggle first** (free). It answers the two open questions (model class, adapter loading, and
real seconds per example) at no cost. Then choose: Kaggle for short/full if the measured speed fits the session limit,
otherwise AWS with the cost estimate updated from the measured speed.
