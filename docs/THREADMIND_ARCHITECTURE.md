# ThreadMind: end-to-end architecture

*Turning fragmented research into connected knowledge.*

| | |
|---|---|
| Repository | https://github.com/dineshrajdhanapathyDD/ThreadMind |
| Live demo | https://main.dlo4jqk5zjy0t.amplifyapp.com (demo mode: recorded outputs, no live inference) |
| Public API | https://scgly0va5h.execute-api.us-east-1.amazonaws.com |
| AWS stack | `threadmind-demo`, us-east-1, AWS CDK (TypeScript), deployed 2026-12-10 |
| Document status | Architecture and design only, written 2026-12-10. Layer D is a proposal; none of it is deployed |

This document describes what exists and what is proposed. Every status, number and resource name comes from a file in this repository or from a read-only check of the deployed stack. The sources are listed in [Sources](#sources).

---

## 1. Executive summary

ThreadMind takes 3 to 6 fragmented research records and returns one structured JSON reconstruction. It contains:
- the claims;
- each claim's evidence status;
- the relationships between records (9 labels);
- contradictions, limitations, research progression and unresolved questions.

Every item cites the supplied record IDs.

The system has four layers.

| Layer | What it does | Status |
|---|---|---|
| **A. Adaptive data engineering** (Adaption Adaptive Data, external) | Tried Invent, Adapt and Expand. Local generators, checked against ThreadMind's rules, built the final training set | Experiments done. All Adaption-generated rows were **rejected**. The final set is 1,020 locally generated rows |
| **B. Model development** (AutoScientist, Qwen/Qwen3.5-4B, LoRA, Kaggle) | Managed LoRA fine-tuning, then a separate baseline-versus-trained evaluation on Kaggle T4 GPUs | Training done. 200-example synthetic evaluation done. Independent validation and model release are **pending** |
| **C. AWS cloud application** (Amplify, API Gateway, Lambda, CloudWatch, SNS, Budgets, CDK) | Public demo serving recorded, verified artifacts read-only | **Deployed and working**, acceptance tests passed |
| **D. Future live inference** (proposed: SageMaker Asynchronous Inference) | Run the approved adapter on new user input | **Planned only**. It needs approvals and is not built |

The main design choice is to keep training, evaluation and serving separate. The public demo has no path to a model, a GPU, Adaption or Kaggle. Its Lambda role can only write its own logs.

---

## 2. Discrepancies between the brief and the repository

These are reported, not silently corrected.

| # | Brief says | Repository and deployed stack show | How this document handles it |
|---|---|---|---|
| D1 | "Amazon DynamoDB: application data" is part of the existing deployment | **No DynamoDB table exists.** `infra/lib/threadmind-demo-stack.ts` creates no DynamoDB, S3 or database resource, and the CloudFormation resource list matches. The demo's data is recorded artifacts bundled read-only inside the Lambda package. The backend's job store (`JOBS` in `app/backend/threadmind_api/main.py`) is an in-memory dict, unused because inference is off | DynamoDB is shown **only in Layer D** (proposed job table). It is never shown as deployed |
| D2 | Layer C lists Amplify, API Gateway, Lambda, DynamoDB, CloudWatch and CDK | The stack also deploys an **SNS topic** (alarm email), **4 CloudWatch alarms**, an **AWS Budgets** budget and an **IAM role**. There are 21 resources in total | They are included as deployed |
| D3 | Kaggle is listed under model training | Kaggle was used **only for evaluation**: private kernels on a single Tesla T4, fp16. AutoScientist (Adaption-managed) did the training | Kaggle is shown as an evaluation-only environment |
| D4 | "Adapt + Expand: 1,000 generated rows; excluded after validation" | Correct. 78 of 100 adapted rows and 230 of 900 expanded rows passed schema checks, and 31 adapted rows passed semantic review. All were still excluded: the passing adapted rows had prompts identical to seed rows, and Adaption's quality grade fell from A to B | Shown as an experiment branch with the full outcome |
| D5 | Option "SageMaker serverless inference, if compatible" | **Not compatible.** Serverless Inference does not support GPUs and allows at most 6 GB of memory ([AWS docs](https://docs.aws.amazon.com/sagemaker/latest/dg/serverless-endpoints.html)). A 4B-parameter model with a LoRA adapter, measured at about 53 s per example on a T4 GPU, is not a fit | Listed as rejected in section 10 |
| D6 | Option "Amazon Bedrock, if a suitable supported model is available" | **Not currently compatible.** Bedrock Custom Model Import supports Qwen3 only as `Qwen3ForCausalLM` and `Qwen3MoeForCausalLM`, and requires transformers 4.51.3 ([AWS docs](https://docs.aws.amazon.com/bedrock/latest/userguide/model-customization-import-model.html)). The adapter uses the `Qwen3_5ForConditionalGeneration` layout and was evaluated with transformers 5.27.0 | Listed as not compatible today, to recheck later |

---

## 3. System architecture (end-to-end diagram)

**Colour key:**

| Colour | Meaning |
|---|---|
| Green | deployed or completed |
| Blue | data and training workflow artifacts |
| Orange | planned or awaiting approval |
| Grey | experiments or excluded artifacts |

Dashed borders mark planned components.

```mermaid
flowchart TB
    %% ---------- Layer A ----------
    subgraph LA["A. Adaptive Data Engineering: Adaption, external, development only"]
        direction LR
        REQ["Output contract<br/>JSON schema, 9 relationship labels,<br/>evidence-status rules"]
        INV["Invent<br/>100 rows generated"]
        ADX["Adapt + Blueprint + Expand<br/>1,000 rows generated"]
        GEN["Local generators v1 + v2<br/>100 seed + 920 rows"]
        QC{"Dataset quality checks<br/>schema, source-ID grounding,<br/>numeric traceability, semantic review"}
        REJ["Rejected<br/>Invent: 0 of 100 passed<br/>Adapt + Expand: all excluded"]
        TRAIN[("threadmind_train_v1<br/>1,020 synthetic rows, 0 errors<br/>5 categories x 204, 7 domains")]
        REQ --> INV & ADX & GEN
        INV --> QC
        ADX --> QC
        GEN --> QC
        QC -- "fail" --> REJ
        QC -- "pass" --> TRAIN
    end

    %% ---------- Layer B ----------
    subgraph LB["B. Model Development: AutoScientist, Qwen, LoRA, Kaggle"]
        direction LR
        UP["Raw upload to Adaption<br/>verified byte-identical"]
        AS["AutoScientist SFT run dc3d7dda<br/>3 of 3 iterations<br/>best internal win rate 0.6684 (target 0.70)"]
        BASE["Base model Qwen/Qwen3.5-4B<br/>Apache-2.0, rev 851bf6e8"]
        ADP[("LoRA adapter v1<br/>r 32, alpha 64, 170 MB safetensors<br/>private: local + private Kaggle dataset")]
        BENCH[("threadmind-bench-v1<br/>200 synthetic held-out rows")]
        KG["Kaggle private kernels, 1x T4, fp16<br/>baseline vs trained, same 200 IDs"]
        RES["200-example results<br/>e.g. relationship macro-F1 0.396 to 0.971<br/>synthetic only, not real-world accuracy"]
        VAL[("ThreadMind-Val v1<br/>200 rows, frozen, private")]
        IV["Independent validation<br/>baseline, v1, enhanced<br/>NOT RUN, needs approval"]
        REL["Model release<br/>PENDING: base identity, licence, approval"]
        UP --> AS
        BASE --> AS
        AS --> ADP
        ADP --> KG
        BASE --> KG
        BENCH --> KG
        KG --> RES
        VAL -.-> IV
        ADP -.-> IV
        IV -.-> REL
    end

    %% ---------- Layer C ----------
    subgraph LC["C. AWS Cloud Application: stack threadmind-demo, us-east-1, DEPLOYED"]
        direction LR
        USER(("Visitor<br/>browser"))
        AMP["AWS Amplify Hosting<br/>React + Vite SPA<br/>HTTPS, HSTS, strict CSP"]
        APIGW["API Gateway HTTP API<br/>GET/POST /api/{proxy+}<br/>throttle 20 rps, burst 40, CORS"]
        LAM["AWS Lambda threadmind-demo-api<br/>FastAPI, Python 3.13 arm64<br/>THREADMIND_PUBLIC=1"]
        ART[("Recorded artifacts in the Lambda package<br/>eval outputs, metrics, reports, benchmark rows<br/>no training rows, no validation rows, no weights")]
        CW["CloudWatch Logs 14 d<br/>+ 4 alarms"]
        SNS["SNS email alerts"]
        BUD["AWS Budgets $5/month"]
        CDK["AWS CDK TypeScript<br/>cdk diff, approved cdk deploy"]
        USER -- "1. load SPA" --> AMP
        USER -- "2. fetch /api/*" --> APIGW
        APIGW -- "3. proxy" --> LAM
        LAM -- "4. read-only" --> ART
        LAM -- "5. JSON response" --> APIGW
        LAM --> CW
        CW --> SNS
        CDK -.-> AMP & APIGW & LAM
    end

    %% ---------- Layer D ----------
    subgraph LD["D. Future Live Inference: PROPOSED, NOT DEPLOYED"]
        direction LR
        JOB[("DynamoDB job table<br/>status + result, TTL")]
        S3IO[("Private S3 bucket<br/>async input/output, model artifact")]
        SM["SageMaker Asynchronous Inference<br/>ml.g5.xlarge, scale to zero<br/>Qwen3.5-4B + approved adapter"]
        CHK["Result validator<br/>schema + source-ID checks<br/>existing /research/validate logic"]
        JOB --- S3IO
        S3IO --> SM
        SM --> CHK
        CHK --> JOB
    end

    %% ---------- cross-layer artifact flow ----------
    TRAIN == "training set" ==> UP
    TRAIN -. "never mixed" .- BENCH
    RES == "recorded outputs + metrics, bundled at build time" ==> ART
    REL -. "only after approval" .-> S3IO
    LAM -. "future: POST /analyze, 202 + job_id" .-> JOB

    %% ---------- legend ----------
    subgraph LEG["Legend"]
        direction LR
        L1["Deployed / completed"]
        L2["Data and training workflow artifact"]
        L3["Planned / awaiting approval"]
        L4["Experiment / excluded"]
    end

    classDef done fill:#d4edda,stroke:#1e7e34,color:#0b2e13;
    classDef flow fill:#dbe9ff,stroke:#1f5fbf,color:#0b1f44;
    classDef planned fill:#ffe5cc,stroke:#d9480f,color:#4a1d00,stroke-dasharray: 5 3;
    classDef excluded fill:#e9ecef,stroke:#6c757d,color:#343a40;

    class AMP,APIGW,LAM,CW,SNS,BUD,CDK,USER,AS,KG,RES,QC,GEN,UP,L1 done;
    class REQ,TRAIN,BASE,ADP,BENCH,VAL,ART,L2 flow;
    class IV,REL,JOB,S3IO,SM,CHK,L3 planned;
    class INV,ADX,REJ,L4 excluded;
```

**How to read it:**
- Thick arrows (`==>`) carry dataset or model artifacts between layers.
- Solid arrows show completed processing or the live request path.
- Dotted arrows are planned flows, or links that are blocked on approval.

An editable draw.io diagram of the deployed AWS layer is in [docs/architecture/threadmind-demo-architecture.drawio](architecture/threadmind-demo-architecture.drawio).

### 3.1 How Adaption Adaptive Data and AutoScientist were used (Layers A and B in detail)

![ThreadMind Adaption and AutoScientist workflow](architecture/threadmind-adaption-workflow.png)

This diagram covers every Adaption call, in order:
- Invent, the seed upload, the estimate quotes, Adapt with Blueprint and Expand, and the quality evaluation;
- the raw upload, `list_models`, `recommend_hyperparams`, the AutoScientist run and the checkpoint download;
- the dataset ID, row count and credits of each call;
- the local controls around those calls: the quote-then-approval gate, the validation gate, the held-out guard, the credit ledger and the adapter verification.

It also shows which outputs were rejected, and what was not used: Visualize, `datasets.publish` and hosted inference. Editable source: [docs/architecture/threadmind-adaption-workflow.drawio](architecture/threadmind-adaption-workflow.drawio).

---

## 4. Component and technology responsibilities

| Component | Layer | Responsibility | Status | Evidence |
|---|---|---|---|---|
| Output contract (schema, 9 labels, evidence rules) | A | Defines the exact JSON the model must produce. Every dataset row and every model output is checked against it | Done | `src/threadmind/`, `config/blueprint.md` |
| Adaption **Invent** | A | Generate a dataset from a prompt | Experiment: 100 rows, **0 passed**, excluded | README "Adaption Integration", `reports/invent_validation.json` |
| Adaption **Adapt + Blueprint + Expand** | A | Rewrite 100 seed rows and expand by 900 similar rows | Experiment: 1,000 rows, **all excluded** | README, `reports/adapted_validation.json` |
| Local generators v1 and v2 | A | Build the training rows with rule checks | Done: 100 + 920 rows | `scripts/`, `reports/step1_generation_report.json` |
| Dataset validators and guards | A, B | Schema, grounding and semantic checks. Refuse held-out rows in training and upload scripts | Done | `src/threadmind/dataset/guards.py`, `reports/dataset_validation.json` |
| `threadmind_train_v1` | A to B | Final training set: 1,020 synthetic rows, 5 categories x 204, 7 domains | Done. Licence pending | `data/training/threadmind_train_v1.jsonl` |
| Adaption **AutoScientist** | B | Managed SFT and recipe search on Qwen/Qwen3.5-4B | Done: run `dc3d7dda`, 3 of 3 iterations | `reports/autoscientist_models.json`, README |
| Qwen/Qwen3.5-4B | B | Base model (Apache-2.0) | Used at revision `851bf6e8`. Identity versus the adapter's declared base is **unresolved** | `reports/KAGGLE_READINESS_REPORT.md` |
| LoRA adapter v1 | B | Task-specific weights (r 32, alpha 64), 170 MB | Downloaded and hash-verified. **Not production-ready, not released** | `reports/KAGGLE_READINESS_REPORT.md` |
| Kaggle private kernels (T4) | B | Baseline and trained inference on the benchmark | Done, 200-example paired runs | `reports/THREADMIND_200_EXAMPLE_EVALUATION_REPORT.md` |
| ThreadMind-Val v1 | B | Frozen, untouched test for the next comparison | Built and frozen. **No model run yet** | `docs/THREADMIND_VAL_V1_DATASET_CARD.md` |
| AWS Amplify Hosting | C | Static SPA hosting, security headers, SPA rewrite | Deployed | `infra/lib/threadmind-demo-stack.ts` |
| API Gateway HTTP API | C | Public API entry, throttling, CORS, access logs | Deployed | same |
| AWS Lambda `threadmind-demo-api` | C | FastAPI (via Mangum) over bundled recorded artifacts. Analyze returns 503 | Deployed | same, `app/backend/` |
| CloudWatch Logs and alarms | C | Logs (14 days), throttle, concurrency, 5xx and traffic alarms | Deployed, all OK | `docs/DEPLOYMENT_REPORT.md` |
| SNS, AWS Budgets | C | Email alerts, $5 monthly budget on tag `Project=threadmind` | Deployed, subscription confirmed | same |
| AWS CDK (TypeScript) | C | Infrastructure as code; `cdk diff` before every approved deploy | In use | `infra/` |
| DynamoDB job table, S3 bucket, SageMaker async endpoint, result validator | D | Live inference on new input | **Proposed only** | section 10 |

---

## 5. Data flow

### 5.1 Development data flow (Layers A and B)
1. **Contract first.** The output schema, relationship labels and evidence rules are fixed before any data is generated.
2. **Adaption experiments:**
   - **Invent** produced 100 rows. After normalisation, 0 passed ThreadMind validation.
   - **Adapt + Blueprint + Expand** produced 1,000 rows. Some passed schema checks, but none was usable (section 2, D4).
   - All of these rows went to the rejected branch. **None is in the training set.**
3. **Local generation.** Generator v1 made 100 seed rows and generator v2 made 920 more. All passed validation with 0 errors.
4. **Upload.** The 1,020 rows were uploaded raw to Adaption, downloaded back and verified byte-identical.
5. **Training.** AutoScientist trained on that dataset ID and returned a LoRA adapter archive (`tgz`). The archive was downloaded and hash-verified.
6. **Evaluation:**
   - The adapter and the benchmark inputs were placed in private Kaggle datasets.
   - Private kernels ran baseline and trained inference on the same 200 benchmark IDs.
   - The outputs were downloaded and scored locally.
7. **Publishing to the demo.** Recorded outputs, metrics and reports are bundled into the Lambda package at build time by `scripts/build_lambda_bundle.py`. That script traces which files the app reads, copies only an allowlist and runs a secret scan.

**Isolation rules:**
- The benchmark and ThreadMind-Val v1 were never uploaded to Adaption or used for generation or training.
- The validation rows are git-ignored and are not in the demo package.

### 5.2 Runtime data flow, current (Layer C)
1. The browser loads the SPA from Amplify over HTTPS.
2. The SPA calls `https://scgly0va5h.execute-api.us-east-1.amazonaws.com/api/*` directly. CORS allows only the Amplify origin.
3. API Gateway throttles the request (20 req/s, burst 40) and proxies it to Lambda.
4. Lambda serves the bundled artifacts read-only. Warm calls took 3 to 28 ms in the logs.
5. `POST /api/research/validate` checks user-supplied records locally, with no model involved.
6. `POST /api/research/analyze` returns **503** because no inference backend is configured.

### 5.3 Runtime data flow, future (Layer D, proposed)
The request flow from the brief, adapted to the measured latency. A synchronous call cannot work: about 53 s per example on a T4, against the 30 s maximum HTTP API integration timeout ([AWS docs](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-quotas.html)). The flow therefore uses the job contract the backend already defines (`POST /analyze` returns `202` with a `job_id`; `GET /jobs/{id}`; `GET /results/{id}`).

```mermaid
sequenceDiagram
    autonumber
    participant FE as React frontend (Amplify)
    participant API as API Gateway HTTP API
    participant L as Lambda (API)
    participant DB as DynamoDB job table (planned)
    participant S3 as Private S3 (planned)
    participant SM as SageMaker async endpoint (planned)<br/>Qwen3.5-4B + approved LoRA
    participant V as Result validator (Lambda, planned)

    FE->>API: POST /api/research/analyze (3-6 records, <= 1 MB)
    API->>L: proxy
    L->>L: validate input (existing schema rules)
    L->>S3: put request payload
    L->>DB: job = queued
    L->>SM: InvokeEndpointAsync(input S3 URI)
    L-->>FE: 202 {job_id, status: queued}
    loop every few seconds
        FE->>API: GET /api/research/jobs/{job_id}
        API->>L: proxy
        L->>DB: read status
        L-->>FE: queued / running / succeeded / failed
    end
    SM->>S3: write output JSON
    SM-->>V: success or failure notification (SNS)
    V->>V: schema + source-ID + grounding checks
    V->>DB: job = succeeded (validated result) or failed (reason)
    FE->>API: GET /api/research/results/{job_id}
    API->>L: proxy
    L-->>FE: structured reconstruction, then visualised in graph and evidence views
```

---

## 6. Training pipeline

| Step | Detail | Result |
|---|---|---|
| Prepared dataset | `threadmind_train_v1`, 1,020 rows, raw (non-adapted), explicit prompt/completion column mapping | Uploaded and verified |
| Configuration | `training_method: instruction` (SFT), `max_iterations` 3, `target_win_rate` 0.70, hyperparameters left to AutoScientist | `config/autoscientist_train_v1.json` |
| Base model | `Qwen/Qwen3.5-4B`, a hybrid architecture (8 of 32 layers use full attention) | |
| Fine-tuning | Best recipe: LoRA r 32, alpha 64, dropout 0.05, 4 epochs, LR 1e-4 cosine, warmup 0.05, all attention and MLP projections | Run `dc3d7dda`, succeeded 2026-12-07 |
| Internal metric | Best win rate **0.6684**, below the 0.70 target. It is a head-to-head win rate against the base model on evaluations derived from the training data. **It is not an accuracy measure** | |
| Artifact | Adapter archive with `adapter_config.json`, `adapter_model.safetensors` (sha256 `a6d98211…d0f7`) and tokenizer files | Private; not in Git |

**Known artifact issue:**
- `adapter_config.json` names `togethercomputer/Qwen3.5-4B` as the base, which is not publicly readable.
- Every structural field and tensor shape matches public `Qwen/Qwen3.5-4B@851bf6e8`.
- Weight identity is **not proven**.

---

## 7. Evaluation pipeline

| Stage | Data | Environment | Status |
|---|---|---|---|
| 5-example smoke tests | benchmark subset | Kaggle T4 | Done |
| 20-example paired evaluation | benchmark subset (4 per category) | Kaggle T4 | Done (historical, small sample) |
| **200-example paired evaluation** | `threadmind-bench-v1`, 40 per category, same IDs for both models | Kaggle private kernels `threadmind-eval-baseline-full` and `-trained-full`; 1x T4, fp16, greedy, transformers 5.27.0, peft 0.22.0 | **Done** |
| Remaining-error analysis | benchmark outputs | local | Done |
| **Independent validation** | ThreadMind-Val v1, 200 rows, frozen, private | planned on Kaggle | **Not run**. Needs approval |
| Three-model comparison | baseline, v1, enhanced (cycle 2) | planned | **Not run** |

Selected 200-example results (baseline → ThreadMind):

| Metric | Baseline | ThreadMind |
|---|---:|---:|
| Schema validity | 0.380 | 0.990 |
| Relationship macro-F1 | 0.396 | 0.971 |
| Claim extraction F1 | 0.399 | 0.896 |
| Evidence attribution accuracy | 0.648 | 0.968 |
| Mean seconds per example (T4) | 61.4 | 53.4 |

**Limits of these results:**
- All data is synthetic and template-generated.
- Benchmark gold answers share 37.1% of sentence skeletons with training.
- Each model had one greedy run.
- These numbers **do not show performance on real research documents**.

The benchmark has also been used for error analysis. ThreadMind-Val v1 is therefore the only untouched test.

---

## 8. AWS deployment architecture (current)

```mermaid
flowchart LR
    U(("Visitor")) -- "HTTPS" --> A["Amplify Hosting<br/>app dlo4jqk5zjy0t, branch main"]
    U -- "HTTPS /api/* (CORS)" --> G["API Gateway HTTP API<br/>scgly0va5h, $default"]
    G -- "Lambda proxy v2.0" --> F["Lambda threadmind-demo-api<br/>512 MB, 15 s, arm64"]
    F --> P[("Bundled recorded artifacts<br/>read-only")]
    F --> LG["CloudWatch Logs<br/>14 days"]
    G --> LG
    LG -. "metrics" .-> AL["4 CloudWatch alarms"]
    AL --> T["SNS topic<br/>threadmind-demo-alarms"]
    T --> E["Owner email"]
    B["AWS Budgets<br/>$5/month"] --> E
    R["IAM role<br/>own log group only"] -.-> F
    classDef done fill:#d4edda,stroke:#1e7e34,color:#0b2e13;
    class A,G,F,LG,AL,T,B,R,U,E done;
    class P done;
```

| Setting | Value |
|---|---|
| Frontend | Amplify manual zip deployment, not Git-connected, so the deploy never needs the private files |
| API | HTTP API rather than REST, for lower cost and so that the account-wide API Gateway logging role (shared with another project) is not touched |
| Backend | FastAPI via Mangum on Lambda, Python 3.13, arm64, 512 MB, 15 s. Public mode: no training rows, no validation rows, a document allowlist, 1 MB body limit, no API docs |
| Concurrency | Uses the account's shared Lambda limit of 10, with no reservation. That is enough for fewer than 10 users, because warm calls take 3 to 28 ms. A quota increase request is open |
| Release path | `build_lambda_bundle.py`, then `cdk diff`, then approved `cdk deploy`. The frontend is built with `VITE_API_BASE`, secret-scanned and zip-uploaded |
| Rollback | `cd infra && npx cdk destroy threadmind-demo` |
| Acceptance | 9 of 9 API checks, 15 of 15 metric rows, 11 pages on desktop and mobile, security headers, HTTP→HTTPS, deep links (`docs/DEPLOYMENT_REPORT.md`) |

---

## 9. Current versus future architecture

| Aspect | Current (deployed) | Future (proposed, not deployed) |
|---|---|---|
| Analysis of new input | Not available; `POST /analyze` returns 503 | Async job; result validated before display |
| Data shown | Recorded Kaggle outputs and metrics | Recorded outputs plus live results for user input |
| Compute | Lambda only | Lambda plus a SageMaker GPU endpoint (scale to zero) |
| State | Stateless; artifacts bundled in the package | DynamoDB job table (TTL) plus private S3 for payloads and the model artifact |
| Model artifact | None in AWS | Approved adapter (or merged weights) in a private, encrypted S3 prefix |
| Lambda IAM | `logs:CreateLogStream`, `logs:PutLogEvents` on its own log group | Adds `sagemaker:InvokeEndpointAsync` on one endpoint, scoped S3 and DynamoDB actions on one bucket prefix and one table |
| Cost profile | About $0.40/month idle | GPU billed per instance-hour while scaled up (section 12) |
| Release gate | Public synthetic demo | Needs independent validation, base identity, licence and release approval |

---

## 10. Future inference architecture (proposal)

### 10.1 Options compared

| Option | Fit for ThreadMind | Cost (us-east-1 on-demand, checked 2026-12-07) | Verdict |
|---|---|---|---|
| **SageMaker Asynchronous Inference** | GPU instances. Requests queue through S3. Processing can take up to 60 min and payloads up to 1 GB. **Can scale to 0 instances** when idle ([AWS docs](https://docs.aws.amazon.com/sagemaker/latest/dg/async-inference-autoscale.html)). Matches the existing 202 + job polling contract | ml.g5.xlarge $1.408/hr while running, $0 at zero instances. Account endpoint quota for ml.g5.xlarge is 2 | **Recommended** |
| SageMaker real-time inference | GPU. Synchronous responses must still fit the 30 s HTTP API limit, which about 53 s per example on T4 exceeds, so a job pattern is needed anyway. Always on unless inference components are used | ml.g5.xlarge $1.408/hr, about $1,028/month if always on | Fallback |
| SageMaker Serverless Inference | **No GPU support**, 6 GB memory maximum ([AWS docs](https://docs.aws.amazon.com/sagemaker/latest/dg/serverless-endpoints.html)) | n/a | Rejected |
| EC2 GPU instance (self-managed server) | Full control over the serving stack. You own patching, scaling and TLS. **The account's G/VT on-demand quota is 0**, so it needs a quota increase first | g4dn.xlarge $0.526/hr (T4, same GPU as Kaggle), g5.xlarge $1.006/hr | Possible later, more operations work |
| Amazon Bedrock Custom Model Import | Fully managed, but Qwen3 support covers only `Qwen3ForCausalLM` and `Qwen3MoeForCausalLM` with transformers 4.51.3 ([AWS docs](https://docs.aws.amazon.com/bedrock/latest/userguide/model-customization-import-model.html)). The adapter targets `Qwen3_5ForConditionalGeneration` | n/a | Not compatible today; recheck |
| Bedrock hosted Qwen models | Fully managed, but cannot load the ThreadMind LoRA adapter, so it would not be the evaluated model | not assessed | Not suitable |
| External GPU providers (Hugging Face Inference Endpoints, the training provider) | Could host an adapter. Data would leave AWS, and their pricing and Qwen3.5 support were **not verified** | not verified | Only if AWS options fail |

### 10.2 Recommended design

- **Endpoint:**
  - SageMaker async endpoint, one ml.g5.xlarge (A10G, 24 GB), 0 minimum and 1 maximum instances.
  - Scale up on backlog, scale in to 0 when idle.
  - Max concurrent invocations per instance: 1.
- **Container:** a PyTorch inference image that loads `Qwen/Qwen3.5-4B` at the pinned revision with the approved adapter, using `AutoModelForImageTextToText` as the Kaggle runs did. Compatibility with a SageMaker container must be **tested first**; it is not yet verified.
- **Storage:**
  - One private S3 bucket: block public access, SSE-KMS, TLS-only bucket policy.
  - Prefixes `model/`, `async-in/`, `async-out/`, with lifecycle expiry on the request and response prefixes.
- **State:** a DynamoDB on-demand table `threadmind-<env>-jobs`, with a TTL on each job.
- **Guards:**
  - Reuse the existing input validation and the 1 MB body limit.
  - Validate every model output with the existing schema and source-ID checks before marking it `succeeded`.
  - Never show unvalidated text.
- **Fallback:** if the endpoint is absent or disabled, `/analyze` keeps returning 503 and the demo keeps working.
- **Delivery:**
  - A separate CDK stack, for example `threadmind-<env>-inference`, so it can be destroyed without touching the demo.
  - `cdk diff` and approval before any deploy.

**Prerequisites before any build:** the gates G1 to G5 in section 14.

---

## 11. Security and IAM boundaries

| Boundary | Current | Future (proposed) |
|---|---|---|
| Internet edge | Amplify (HTTPS, HSTS, CSP limited to execute-api in us-east-1, `frame-ancestors 'none'`). HTTP API with a global throttle and CORS restricted to the Amplify origin | Same. AWS WAF can protect the Amplify Hosting app but **not an HTTP API** ([AWS docs](https://docs.aws.amazon.com/waf/latest/developerguide/how-aws-waf-works-resources.html)). If per-IP rate limiting is needed for GPU cost control, add it in Lambda, or move the API behind a REST API or CloudFront |
| Lambda role | Write own logs only. No access to S3, DynamoDB, SageMaker, Adaption or Kaggle | Least-privilege additions on named ARNs only. No `*` actions or resources |
| Model endpoint | none | SageMaker execution role reads `model/`, writes `async-out/`. No public endpoint; invoked only by the API Lambda |
| Secrets | None needed at runtime. The Adaption and Kaggle keys stay on the developer machine and never enter AWS or Git | No change. If a token becomes necessary, store it in Secrets Manager |
| Release supply chain | Allowlisted bundle, secret scan of the bundle and frontend, `cdk diff` review | Same, plus a hash check of the adapter before upload |
| Monitoring | 4 alarms → SNS email; budget email | Add endpoint backlog and instance-count alarms, plus a GPU-hours alarm |

---

## 12. Data governance and licensing

| Asset | Where it lives | Public? | Licence status |
|---|---|---|---|
| Source code, infra, docs | GitHub | Yes | Apache-2.0 |
| `threadmind_train_v1` (1,020 rows) | GitHub, Adaption (raw upload) | In the repo; **not** in the demo package | **Pending**, excluded from Apache-2.0 |
| `threadmind-bench-v1` (200 rows) | GitHub, private Kaggle dataset | In the repo; rows browsable in the demo | **Pending** |
| ThreadMind-Val v1 (200 rows) | Local only (git-ignored). Only the manifest and hash are public | **No** | Private |
| Adaption Invent, Adapt and Expand outputs | `data/processed/`, `data/raw/` (excluded artifacts) | In the repo as experiment records | Excluded: Adaption output terms not verified |
| Adaption export of the training upload | `data/training/uploaded/…jsonl` | In the repo as an integrity record | Excluded while the training licence is pending |
| LoRA adapter and checkpoint | Local (git-ignored), private Kaggle dataset | **No** | Release and licence pending |

**Rules the architecture enforces:**
- Every record is synthetic and flagged.
- Held-out data is never uploaded for training: `guards.py` refuses it.
- The public demo excludes training rows, validation rows and weights.
- Future live inputs are user content, so the retention period (the TTL) and a notice in the UI must be decided before launch.

---

## 13. Cost considerations

| Item | Basis | Estimate |
|---|---|---|
| Current demo, idle | Amplify, Lambda, API Gateway, CloudWatch, at low traffic | About $0.40/month |
| Current demo, 10,000 visits | same | About $2.30/month |
| Current demo, worst case | Throttle and concurrency bound | About $150/month ceiling. Amplify data transfer at $0.15/GB is uncapped |
| Future async GPU endpoint | ml.g5.xlarge $1.408 per instance-hour, billed only while scaled up | For example, 2 h of judged demos ≈ $2.82, plus cold-start minutes each time it scales up from 0 |
| Future real-time endpoint, always on | 730 h × $1.408 | About $1,028/month (why scale to zero matters) |
| Future S3, DynamoDB, logs | on-demand | Cents per month at demo volume |
| Training and evaluation | Adaption credits (20 used so far), Kaggle free GPU quota | No AWS cost so far |

The prices are on-demand us-east-1 figures from the AWS Price List API, checked 2026-12-07. Re-quote them before building anything. A budget sends an alert; it does not cap spending.

---

## 14. Architectural risks and pending decisions

| ID | Risk or decision | Impact | Owner action |
|---|---|---|---|
| G1 | **Independent validation not run** on ThreadMind-Val v1 | No untouched evidence for the adapter | Approve Kaggle GPU runs (baseline, v1) |
| G2 | **Base-model identity unresolved** (`togethercomputer/Qwen3.5-4B` vs `Qwen/Qwen3.5-4B`) | Blocks release and reproducible serving | Get confirmation from the training provider or Adaption |
| G3 | **Dataset licences pending** (training, benchmark) | Blocks model and data release | Choose licences |
| G4 | **Model release approval pending**; the adapter is not production-ready | Live inference cannot use it yet | Release checklist |
| G5 | Serving compatibility of the Qwen3.5 hybrid architecture in a SageMaker container is untested | The design may need a custom container | Small test after G1 to G4 |
| R1 | 53 s per example on T4; latency on A10G not measured | User experience, cost per request | Benchmark before launch; keep the async design |
| R2 | Cold start of a GPU endpoint scaling up from 0 (instance launch, model download and load); not measured | A long wait before the first result after idle | Show a queued state; optional warm-up before demos |
| R3 | GPU cost abuse from public submissions | Cost | Max 1 instance, per-IP limit, GPU-hours alarm, budget |
| R4 | Shared Lambda concurrency of 10 | Throttling under a spike or other functions | Quota request open; alarms in place |
| R5 | React Router 6.30.6 has 4 advisories (low exposure) | Security hygiene | Plan a v7 upgrade |
| R6 | Results are synthetic only | Could be misread as real-world accuracy | Keep the caveats in the UI and docs |
| D-open | Retention period for live user inputs; whether live inference is worth the GPU cost at all | Governance, cost | Decide before Layer D |

---

## 15. Current limitations

- No live inference. The demo shows recorded outputs only.
- All training, benchmark and validation data is synthetic.
- Evaluation is a single greedy run per model on a synthetic benchmark that shares templates with training.
- Independent validation has not been run. The 0.6684 win rate is an internal training metric.
- The adapter's declared base differs from the public base used for evaluation.
- There is no persistent state in AWS, and none is needed for the current demo.

---

## 16. Future roadmap

1. **Validate:** run ThreadMind-Val v1 for the baseline and v1 (G1).
2. **Targeted cycle 2:** fix failed-replication evidence status and caveat handling with new training rows and a new AutoScientist run, after a credit quote and approval (`docs/THREADMIND_ENHANCEMENT_PROPOSAL.md`). Then run the three-model comparison.
3. **Release gates:** resolve the base identity, licences and release approval (G2 to G4), then publish the adapter and model card.
4. **Serving test:** one capped SageMaker test of the container and the A10G latency (G5, R1), with cost quoted first.
5. **Layer D build:** a separate CDK stack (async endpoint, S3, DynamoDB, result validator), after `cdk diff` and approval.
6. **Hardening:** per-IP limits, a GPU cost alarm, the React Router v7 upgrade, and splitting the frontend bundle.

---

## 17. Three-minute explanation for judges

> **What it is.** Research is scattered across papers that support, contradict or quietly fail to replicate each other. ThreadMind takes a handful of those records and rebuilds the picture as structured JSON. That includes the claims, their evidence, the links between studies, the contradictions and the open questions. Every statement points back to the record it came from.
>
> **Layer A, data.** The output contract came first: a strict JSON schema with nine relationship labels and evidence rules. We tried Adaption's Adaptive Data tools on it. Invent produced 100 rows and none passed our checks. Adapt and Expand produced 1,000 rows and none was usable. That negative result mattered: generic generation could not keep source IDs and numbers exact. So we built rule-checked local generators and produced 1,020 clean synthetic rows across 5 categories and 7 domains. No Adaption-generated row is in the training set.
>
> **Layer B, model.** Adaption AutoScientist fine-tuned a LoRA adapter on Qwen3.5-4B in three iterations. Its internal win rate was 0.6684, which is a training signal, not accuracy. We then evaluated independently on Kaggle GPUs: baseline against trained on the same 200 held-out synthetic examples. Schema validity rose from 0.38 to 0.99 and relationship F1 from 0.40 to 0.97. These are synthetic results, and we say so. A separate validation set of 200 rows is frozen and untouched, waiting for the next run. Release waits on that run, a base-model identity question and licence decisions.
>
> **Layer C, AWS.** The live demo runs on Amplify, an API Gateway HTTP API and one Lambda, all defined in CDK. It serves the recorded evaluation outputs read-only, costs well under a dollar a month at rest, and has throttling, alarms and a budget. Its Lambda can only write its own logs; it cannot reach a model, a GPU or any training data.
>
> **Layer D, next.** Live analysis is designed but not built. A single analysis took about 53 seconds on a T4 GPU, longer than API Gateway's 30-second limit, so the design is asynchronous. Lambda queues a job and SageMaker Asynchronous Inference runs Qwen with the approved adapter on a GPU that scales to zero. A validator checks every answer against the schema and sources before the user sees it. It will be built only after validation and release approval.

---

## Sources

**Repository:**
- `README.md`
- `infra/lib/threadmind-demo-stack.ts`
- `app/backend/threadmind_api/main.py` and `schemas.py`
- `docs/ADAPTION_INTEGRATION.md`
- `docs/DEPLOYMENT_REPORT.md`
- `docs/LICENSING.md`
- `reports/KAGGLE_READINESS_REPORT.md`
- `reports/THREADMIND_200_EXAMPLE_EVALUATION_REPORT.md`
- `docs/THREADMIND_VAL_V1_DATASET_CARD.md`

**Deployed stack:** read-only CLI checks on 2026-12-10 (resource list, Lambda configuration, alarms, budget).

**AWS documentation** (linked inline; content was rephrased for compliance with licensing restrictions):
- SageMaker Serverless Inference
- SageMaker async autoscaling
- Bedrock Custom Model Import architectures
- HTTP API quotas
- AWS WAF protected resources

**Prices:** AWS Price List API, us-east-1, checked 2026-12-07.
