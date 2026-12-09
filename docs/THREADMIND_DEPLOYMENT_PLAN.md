# ThreadMind public web deployment: plan, cost and security report

**Status: proposal. Nothing has been provisioned.**
- Discovery used read-only AWS calls only, on 2026-12-09.
- The project AWS account (an IAM admin user), CLI default region `us-east-1`.
- The AWS MCP server returned `TOKEN_EXPIRED`, so the AWS CLI was used instead.

## 1. Discovery findings
| Item | Finding |
|---|---|
| Frontend | Vite 6 + React 18 + TypeScript. Production build `dist/`: 0.86 MB (JS 854 kB, 251 kB gzipped). All API calls use relative `/api/...` paths, proxied to `:8000` in dev |
| Backend | FastAPI 0.139 + Pydantic 2.12 + jsonschema 4.24 (Python 3.13 locally). Read-only over repo files. `/api/research/analyze` already returns 503 because no inference backend exists, and none can be enabled by configuration |
| Files the backend reads | `reports/` (JSON + Markdown), `data/` (train v1, bench v1, seed, gen v2 for stats and rows), `docs/` (Markdown), and 2 small JSON files from the adapter folder (`adapter_config.json`, `trainer_state.json`). It does **not** read the adapter weights (`adapter_model.safetensors`, 170 MB) or the validation rows |
| Lambda adapter | `mangum` is installed locally. FastAPI on Lambda through Mangum is a standard pattern |
| Existing AWS | 11 Amplify apps, 46 stacks, 13 HTTP APIs, 12 REST APIs. No ThreadMind resources. `us-east-1` is CDK-bootstrapped. The account-wide API Gateway CloudWatch role belongs to the RoadGuard stack and must not be touched |
| GitHub | `github.com/dineshrajdhanapathyDD/ThreadMind` is **public** with 1 commit (`first commit`). It already contains `data/` (train v1, bench v1, seed, gen v2, Adaption raw downloads and adapted/invented rows), `reports/` and `scripts/`. It does **not** contain `app/`, `README.md`, the validation set (`data/validation/` is untracked) or any weights |

## 2. Proposed architecture
```
 Visitor (browser, desktop or mobile)
        │ HTTPS
        ▼
 AWS Amplify Hosting (static)                     https://main.<appId>.amplifyapp.com
   - Vite production build (dist/) uploaded as a manual deployment (no Git connection)
   - SPA rewrite: unknown paths -> /index.html (React Router)
        │ fetch(VITE_API_BASE + "/api/...")  HTTPS, CORS
        ▼
 Amazon API Gateway HTTP API                      https://<apiId>.execute-api.us-east-1.amazonaws.com
   - Routes: ANY /api/{proxy+}
   - CORS: only the Amplify origin, methods GET/POST
   - Throttling: 20 requests/s, burst 40 (caps cost if abused)
        │ Lambda proxy integration (payload v2)
        ▼
 AWS Lambda  threadmind-demo-api  (Python 3.13, arm64, 512 MB, 15 s timeout, reserved concurrency 5)
   - FastAPI app via Mangum, THREADMIND_PUBLIC=1 (public demo mode)
   - Package = backend code + src/threadmind + a whitelisted copy of reports/, docs/, data/ files
     (no adapter weights, no validation rows, no secrets)
        │
        ▼
 Amazon CloudWatch Logs  (Lambda logs, 14-day retention; API access logs, 14-day retention)
```

**Why this design:**
- It has no servers or containers and nothing billed per hour. All costs are per request, per GB served and per GB of logs.
- **Why a manual Amplify deployment instead of a Git connection:** the GitHub repository does not contain `app/` yet. A Git-connected build would require pushing the app, and with it the frozen validation set, to a public repo. A manual deployment needs no push. An `amplify.yml` is still added, so you can switch to Git-based builds later.
- **Why an HTTP API instead of a REST API:** about 70% cheaper ($1.00 vs $3.50 per million requests). It has built-in CORS and throttling, and creates no `AWS::ApiGateway::Account`, so the RoadGuard role is untouched.
- **Why a Lambda Function URL alone was not chosen:** it has no request throttling. The API Gateway throttle plus Lambda reserved concurrency bound both cost and abuse.
- **Infrastructure as code:** one CDK (TypeScript) stack, `threadmind-demo`, with the Amplify app and branch, Lambda, HTTP API, log groups and IAM role. `cdk destroy` removes everything. The built `dist/` zip is then uploaded with `aws amplify create-deployment` / `start-deployment`.
- **Naming and tags:**
  - Names: `threadmind-demo-api`, `threadmind-demo-web`.
  - Tags: `Project=threadmind`, `Environment=demo`, `Owner=dines`, `ManagedBy=cdk`.

## 3. Estimated monthly cost (us-east-1)
**Verified unit prices** (AWS Price List API, read 2026-12-09):

| Service | Unit price |
|---|---|
| API Gateway HTTP API | $1.00 per million requests (first 300 M) |
| Lambda requests | $0.20 per million |
| Lambda compute, arm64 | $0.0000133334 per GB-second (tier 1) |
| Amplify Hosting data served | $0.15 per GB |
| Amplify artifact storage | $0.023 per GB-month |
| Amplify build minutes | $0.01 per build minute (not used: manual deployment has no build) |
| CloudWatch Logs ingestion | $0.50 per GB |
| CloudWatch Logs storage | $0.03 per GB-month |

**Assumptions (estimates, not measurements):**
- One visit loads the 251 kB gzipped bundle plus about 10 API calls (the snapshot is about 50 kB).
- Each API call takes about 300 ms at 512 MB.
- Lambda's monthly free allowance (1 M requests, 400,000 GB-seconds) applies.
- The 12-month free tiers for API Gateway and Amplify are assumed **not** to apply, because the account is older than 12 months.

| Scenario (estimate) | Visits/month | API calls | Lambda | HTTP API | Amplify data out | Logs | **Total** |
|---|---|---|---|---|---|---|---|
| Idle | 0 | 0 | $0 | $0 | $0 | $0 | **≈ $0.00** (storage of a 0.3 MB artifact rounds to $0) |
| Judging traffic | 1,000 | 10,000 | $0 (free allowance) | $0.01 | 0.5 GB → $0.08 | < $0.01 | **≈ $0.10** |
| Busy | 10,000 | 100,000 | $0 (free allowance) | $0.10 | 5 GB → $0.75 | ≈ $0.05 | **≈ $0.90** |
| Abuse at the throttle ceiling, 24 h | (n/a) | 1.73 M/day (20 req/s) | $0.35 requests + $3.46 compute (259,200 GB-s/day once the monthly free allowance is used up, after about 1.5 days) | $1.73/day | small (API only) | ≈ $0.40/day | **≈ $6 per day of sustained abuse** (a lower throttle, e.g. 5 req/s, cuts this to about $1.50/day) |

There are no hourly charges: no NAT Gateway, load balancer, database, container or GPU. A budget alert is optional ($0, uses AWS Budgets free actions) and isn't included unless you ask.

## 4. AWS services and permissions required
| Service | Used for | Permissions needed (your admin user has them) |
|---|---|---|
| CloudFormation / CDK | create and destroy the stack | `cloudformation:*` on `threadmind-demo`, the CDK bootstrap roles (existing) |
| IAM | 1 Lambda execution role: only `AWSLambdaBasicExecutionRole` (write own logs) | `iam:CreateRole`, `PutRolePolicy`, `PassRole` |
| Lambda | backend function | `lambda:CreateFunction`, `UpdateFunctionCode`, `PutFunctionConcurrency`, `AddPermission` |
| API Gateway v2 | HTTP API, route, stage, throttling, access logs | `apigateway:*` on the new API |
| Amplify | app, branch, manual deployment | `amplify:CreateApp`, `CreateBranch`, `CreateDeployment`, `StartDeployment` |
| CloudWatch Logs | two log groups, 14-day retention | `logs:CreateLogGroup`, `PutRetentionPolicy` |
| S3 | CDK asset upload (existing `cdk-hnb659fds-assets-…` bucket) | existing bootstrap |

The Lambda role has **no** access to S3, Bedrock, SageMaker, Adaption, Kaggle or any other service. It can only write its own logs.

## 5. Changes needed in the application
**Backend** (an additive "public demo mode", switched on by `THREADMIND_PUBLIC=1`; local development is unchanged):
1. **Lambda entry point:** `app/backend/threadmind_api/lambda_handler.py` (Mangum).
2. **CORS:** origins come from `ALLOWED_ORIGINS`, set to the exact Amplify URL. No wildcard, no credentials, methods GET/POST.
3. **Documents:** public mode serves a whitelist only. It drops `kaggle-readiness` (local and Kaggle paths, CLI commands), `usage-log`, `project-status` and `repository-audit` (internal working notes). It keeps:
   - the evaluation reports (200- and 20-example);
   - the remaining-error analysis;
   - the validation card, independence audit and gold-label policy;
   - the enhancement proposal and validation plan;
   - the release checklist;
   - the generated model card, dataset card and reproducibility guide.
4. **Dataset rows:** by default, public mode serves row browsing only for the 200-row benchmark (already used by the demo examples). For train v1, seed and gen v2 it shows statistics, hashes and validation results, but not rows. This follows your instruction to keep training data out of public assets; see open decision 2.
5. **Validation set:** ThreadMind-Val v1 metadata (rows, sha256, categories, slices) is added from `data/validation/MANIFEST.json`, with "no model has been evaluated on this set". The validation rows are not packaged or served.
6. **Limits and errors:**
   - Request bodies are capped at 1 MB (the current dataset-validation limit is 20 MB, above Lambda's 6 MB payload limit).
   - Uncaught errors return a generic `{"detail": "Internal error"}` and are logged server-side. No tracebacks or paths reach visitors.
7. **No debug surface:** `/docs`, `/redoc` and `/openapi.json` are disabled in public mode, and debug is off.
8. **Inference stays off:** `/api/research/analyze` keeps returning 503 with the visitor-facing text "Live inference is currently unavailable in this public demo. Recorded outputs are shown instead." There is no code path to a model, GPU, Adaption or Kaggle.

**Frontend:**
1. **API location:** `VITE_API_BASE` (empty in dev, so the proxy still works; the API Gateway URL in production). It is used for fetches and for report download links.
2. **Error message:** when the API is unreachable in production, visitors see a public-friendly message, not the `uvicorn` command.
3. **Research Intelligence:** keeps the recorded demo examples and local format validation. New submissions show "Live inference is unavailable; this submission has not been analysed by a model."
4. **Hosting config:** `amplify.yml` (for a later Git-based build) and the SPA rewrite rule (set in the CDK stack).

**Not changed:** benchmark scores, result files, frozen datasets, adapter, evaluation scripts.

## 6. Security checklist (to be executed before going public)
| Check | How |
|---|---|
| No secrets in frontend source or bundle | scan `app/frontend/src` and `dist/` for AWS key patterns (`AKIA`, `aws_secret`), Kaggle and Adaption keys, `.env` values, account ID, local paths |
| No secrets in the Lambda package | same scan over the packaged files; the package is built from an explicit allowlist, so `.env`, `.aws`, `kaggle.json` and `reports/adaption_*` are never copied |
| No weights or private data | the package excludes `*.safetensors`, `*.tgz`, `models/` (except the 2 metadata JSON files), `data/validation/*.jsonl`, `kaggle/` |
| Internal files not reachable | no static file serving; document keys map only to a fixed whitelist; dataset keys map to a fixed dict; no user-supplied paths |
| Input validation | Pydantic models (3-6 records, IDs regex, text 10-8,000 characters), 1 MB body cap, query limits (`limit` ≤ 100) |
| CORS | test that the Amplify origin is allowed and any other origin gets no `Access-Control-Allow-Origin` |
| Debug off, no environment leakage | docs disabled; generic 500 handler; `/api/health` returns only status and mode |
| No paid inference | `INFERENCE = None`, analyze returns 503; Lambda role has no permissions beyond logs |
| Cost bound | HTTP API throttle 20 rps / burst 40, Lambda reserved concurrency 5 |

## 7. Test plan before publishing
- **Local:** all Python tests (76 now), plus new tests for public mode:
  - CORS allowed and denied;
  - the document whitelist;
  - training rows blocked;
  - body-size limit;
  - generic 500;
  - docs disabled;
  - validation metadata present with "no model evaluated".
- **Frontend:** tests (21 now) plus a base-URL test, the TypeScript check and the production build.
- **Browser:** smoke test of all 11 pages on desktop and 390 px mobile against the production build served locally with public mode on, then against the deployed URL. Console errors recorded. `verify_app_metrics.py` against the deployed URL (200-example table equals the scored files).
- **After deploy:**
  - HTTPS on both URLs;
  - a CORS check with `curl -H "Origin: https://evil.example"`;
  - the secret scan over the downloaded deployed bundle;
  - Lambda and API Gateway configuration read back (concurrency, throttle, role policy).

## 8. Deployment steps after approval
1. Implement the public-mode changes and tests, then run the full test suite.
2. `cdk diff`, shown to you before deploy.
3. `cdk deploy threadmind-demo` in the background, with logs.
4. Build the frontend with `VITE_API_BASE=<api url>`, scan it, zip it, then `aws amplify create-deployment` + upload + `start-deployment`.
5. Verify, take screenshots, write the security verification report, update the README, and create the architecture diagram (draw.io + PNG).
6. **Teardown:** `npx cdk destroy threadmind-demo`. It deletes the Amplify app, API, Lambda and log groups.

## 9. Open decisions
1. **Approve deployment, region `us-east-1` and the cost above.** Region `us-east-1` is where your other demos run.
2. **Dataset Explorer rows in the public site.**
   - Default above: benchmark rows only, training statistics without rows.
   - The training rows are already public in your GitHub repository, so the alternative is to show them too.
3. **Note (no action taken):** your public GitHub repo already exposes the training data, Adaption raw downloads and internal reports. Pushing the current working tree later would also publish `data/validation/` (the frozen validation set) unless it is git-ignored first.
