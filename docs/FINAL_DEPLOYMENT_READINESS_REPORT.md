# ThreadMind: final deployment readiness report (no deployment)

**Date:** 2026-12-10.

**Scope:** an audit and preparation only. No AWS resource was created, changed or deleted, nothing was staged, committed or pushed, and no files were deleted.

**AWS calls made:** read-only calls only (STS, Lambda account settings, Service Quotas, SSM bootstrap version, CloudFormation, Amplify and Budgets describe calls, Price List). `cdk diff` was **not** run, because it uploads its template to the CDK bootstrap bucket. Only the local `cdk synth` was run.

## 1. Executive summary
**Verdict: technically ready to deploy, with no blockers.** The deployment still needs your approvals (section 12).

| Area | Status |
|---|---|
| GitHub and working tree | READY |
| Licensing and data protection | READY (one decision open: Adaption downloads already public) |
| Infrastructure (CDK template) | READY |
| IAM and security | READY |
| Lambda concurrency | NEEDS ATTENTION (shared account quota of 10) |
| Dependency advisories | NEEDS ATTENTION (react-router 6.x; build-time packages) |
| Cost and budget | READY (budget is an alert, not a cap; tag activation unconfirmed) |
| Application tests and public-mode behaviour | READY |
| Deployment blockers | none technical |

## 2. GitHub and working tree
| Check | Result | Status |
|---|---|---|
| Branch | `main` | READY |
| Local HEAD vs `origin/main` | both `80a2154`, ahead/behind 0/0 | READY |
| Latest commit | `80a2154 docs(readme): note that the validation generator and check script are kept private` | READY |
| Remote | `https://github.com/dineshrajdhanapathyDD/ThreadMind.git` | READY |
| Tracked changes | none | READY |
| Untracked files | the 5 intentional exclusions below | READY |

**Remaining untracked files.** All 5 were secret-scanned with 0 findings; they contain no credentials.

| File | Size | Classification | Content |
|---|---:|---|---|
| `src/threadmind/dataset/generator_val.py` | 24.5 kB | **Private**: validation generator | deterministic generator that can rebuild the frozen validation rows |
| `src/threadmind/dataset/validation_topics.py` | 11.4 kB | **Private**: validation topics | the 21 held-out topic definitions |
| `scripts/build_validation_set.py` | 19.2 kB | **Private**: validation build/check script | builds, gates and freezes ThreadMind-Val v1 |
| `tests/test_validation_set.py` | 6.6 kB | **Private**: tests for the above | imports the private generator |
| `reports/eval/kaggle_download_trained_full/tm/data/benchmarks/threadmind_bench_v1.jsonl` | 1.25 MB | **Benchmark copy, licence pending** | byte-identical to the tracked `data/benchmarks/threadmind_bench_v1.jsonl` (sha256 `c8ec0b65…`), downloaded with the Kaggle outputs. No model outputs, credentials or validation rows. The Kaggle model outputs from the same directory are already committed |

**Ignored local files that are present (not in Git, not in the Lambda bundle):** `.env`, `data/validation/threadmind_val_v1.jsonl`, `models/checkpoints/` and `build/lambda/`. `kaggle/` contains only the tracked smoke-test notebook; its private inputs, push folders and zips are ignored.

## 3. Licensing and data protection
| Boundary | Public documentation (`origin/main`) | Status |
|---|---|---|
| Source code under Apache-2.0 | `LICENSE` (official text), `NOTICE`, README "License", `pyproject.toml`, both `package.json` files | READY |
| Training dataset: licence pending | README, `docs/LICENSING.md` §2b, release guide and checklist | READY |
| Adaption Invent/Adapt/Expand downloads: excluded | README, `docs/LICENSING.md` §2a | READY, but **the files are still in the public repo** (they have been since the first commit). Decision needed |
| Adaption export of the training upload: excluded pending the training licence | `docs/LICENSING.md` (own subsection), README, checklist | READY |
| ThreadMind-Val v1 private | rows git-ignored and absent from `origin/main`; README note; `docs/LICENSING.md` §2c | READY |
| Validation generator and check script private | absent from `origin/main`; README "Kept private" note | READY. The dataset card, independence audit and gold-label policy still name `generator_val.py` / `build_validation_set.py` as the method; the README note explains they are private |
| LoRA adapter and weights not distributed | none in `origin/main`; NOTICE says "NOT included" | READY |
| Public demo | serves no training rows, no validation rows, no internal reports (verified, §8) | READY |

## 4. Infrastructure review (synthesized template, stack `threadmind-demo`)
Synthesized locally: 21 resources plus CDK metadata. There are no VPC, NAT, EC2, RDS, SageMaker or GPU resources, and no `AWS::ApiGateway::Account`, so the account-wide RoadGuard logging role is untouched. The stack does not exist in AWS yet (checked read-only), and neither does `threadmind-demo-web` or `threadmind-demo-monthly`.

| Item | Configured value | Status |
|---|---|---|
| Lambda | `threadmind-demo-api`, python3.13, arm64, 512 MB, 15 s timeout, handler `lambda_entry.handler` | READY |
| Lambda package | 544 files, 13.7 MB unzipped. The Lambda limit is 250 MB unzipped / 50 MB zipped. Dependencies are Linux arm64 / CPython 3.13 wheels | READY |
| Bundle content | 72 project files, traced and allowlisted. Across all 44 endpoint checks the responses are byte-identical to the repo. No adapter weights, validation rows, training rows or `.env`. 0 secret findings | READY |
| Gzip over Lambda | compressed responses are base64-encoded by Mangum and decode correctly (tested with an HTTP API v2 event) | READY |
| Environment variables | `THREADMIND_PUBLIC=1`, `ALLOWED_ORIGINS` (a CloudFormation reference to the Amplify domain), `MAX_BODY_BYTES=1048576`. **No secrets**; no Adaption, Kaggle, HF or AWS keys | READY |
| HTTP API throttling | stage `$default`: 20 req/s, burst 40; no route overrides | READY |
| Request size | the app rejects bodies over 1 MB (413); HTTP API payload limit 10 MB; Lambda 6 MB | READY |
| CORS | origin `https://main.<Amplify domain>` only; GET/POST; header `content-type`; no credentials; max-age 600. The app applies the same rule | READY |
| Routes and auth | `GET` and `POST /api/{proxy+}`, no authorizer (public read-only demo by design) | READY |
| Log retention | `/aws/lambda/threadmind-demo-api` and `/aws/apigateway/threadmind-demo-api`, 14 days, deleted with the stack | READY |
| Access log fields | requestId, ip, time, method, path, status, latency, error, errorType, integrationStatus, integrationError | READY |
| Alarms (to SNS email) | Lambda Throttles ≥ 1 in 5 min; account ConcurrentExecutions ≥ 8 (1-min max); API 5xx ≥ 25 in 5 min; API Count ≥ 30,000 in 1 h. Missing data is not breaching; OK actions are on | READY |
| Budget | `threadmind-demo-monthly`, USD 5/month, filter `user:Project$threadmind`, credits and refunds excluded; email at ACTUAL > 50%, ACTUAL > 100%, FORECASTED > 100% | READY (see §7) |
| Amplify | app `threadmind-demo-web`, branch `main` (PRODUCTION, auto-build off, manual deployments), SPA rewrite to `/index.html`, headers CSP / HSTS / nosniff / X-Frame-Options DENY / Referrer-Policy / Permissions-Policy | READY |
| Alert email | passed at run time (`-c alertEmail=…`); not stored in the repository | READY |
| Account ID | comes from the active credentials (`CDK_DEFAULT_ACCOUNT`); no literal in the source | READY |
| CDK bootstrap | `us-east-1` bootstrap version 32 (SSM `/cdk-bootstrap/hnb659fds/version`) | READY |

## 5. IAM and security findings
| Finding | Status |
|---|---|
| Lambda role trust: `lambda.amazonaws.com` only. Inline policy: `logs:CreateLogStream` and `logs:PutLogEvents` on its own log group only. No managed policies, no `*` actions or resources | READY |
| Invoke permissions: `apigateway.amazonaws.com` only, with `SourceArn` limited to this API's `/*/*/api/{proxy+}` | READY |
| The function cannot call Bedrock, SageMaker, S3, Adaption, Kaggle or any other service. The bundle imports none of `adaption`, `kaggle`, `torch`, `transformers`, `boto3`, `requests` or `httpx` | READY |
| The deploying user is an IAM admin (needs CloudFormation, IAM, Lambda, API Gateway, Amplify, Logs, SNS, CloudWatch and Budgets permissions) | READY |
| **react-router 6.30.6 (production).** 4 advisories (1 high, 3 moderate): open redirects via `<Link>`/`useNavigate`/`redirect()`, SSR hydration constructor injection, and a ReDoS in `matchPath`. No 6.x fix exists; the fix is v7.18.3+ (a major upgrade). **Exposure:** all navigation targets in the app are hard-coded constants; there is no SSR, data router, loaders or `redirect()`; the ReDoS can only slow the visitor's own browser | NEEDS ATTENTION: accept for the demo, or approve a react-router v7 upgrade (an application change) |
| Dev-only frontend packages (vitest, vite, esbuild, tinypool): 2 critical, 2 high, 2 moderate. They are **not shipped** in `dist/` and affect only the local dev/test server | NEEDS ATTENTION (housekeeping) |
| Infra build-time packages: `aws-cdk-lib` 2.261 → `minimatch` / `brace-expansion` DoS advisories. Fix in `aws-cdk-lib` 2.278 (minor). They run only on the deploying machine | NEEDS ATTENTION (optional minor upgrade) |
| Secret scans: committed tree, frontend `src` and `dist`, Lambda bundle and untracked files: 0 high, 0 medium | READY |

## 6. Lambda concurrency risk
| Item | Value (read 2026-12-10) |
|---|---|
| Account concurrency quota (`L-B99A9384`, us-east-1) | **10** (AWS default 1,000) |
| Unreserved concurrency | 10 (no function has a reservation) |
| Functions in the region | 90 |
| Pending quota-increase requests | none |
| Can ThreadMind reserve concurrency now? | **No.** Reservations may not exceed unreserved − 100 |

- **Quota increase:** required only if ThreadMind should have its own reservation. It is not required to deploy.
- **Recommended setting:** none for now (`reservedConcurrency: null`). After a quota increase to ≥ 105, set `reservedConcurrency: 5` in `infra/cdk.json`.
- **Impact on other functions:** the 10 are shared. While ThreadMind runs N executions, every other function in us-east-1 has 10 − N.
  - Synchronous callers elsewhere get throttled immediately.
  - Asynchronous events are retried by Lambda for up to 6 hours.
  - Equally, other functions can starve ThreadMind, whose visitors would then get HTTP 500.
- **Expected load:** warm requests take 1-20 ms locally, so normal use needs about 1 execution. Cold starts take about 3.5 s locally. The frontend sends at most 4 requests at a time per tab.
- **Detection:** the `threadmind-demo-lambda-throttles` and `threadmind-demo-account-concurrency-high` alarms.

**Status: NEEDS ATTENTION.** It is acceptable for a low-traffic demo, and the risk is documented.

## 7. Cost estimates and budget readiness
Unit prices were re-read from the AWS Price List API on 2026-12-10 and are unchanged from the earlier estimate:

| Item | Price |
|---|---|
| HTTP API | $1.00 per million requests |
| Lambda requests | $0.20 per million |
| Lambda arm64 compute | $0.0000133334 per GB-s |
| CloudWatch Logs ingestion | $0.50 per GB |
| CloudWatch Logs storage | $0.03 per GB-month |
| Amplify data served | $0.15 per GB |
| Amplify storage | $0.023 per GB-month |
| Internet data transfer out | $0.09 per GB |
| CloudWatch alarm | $0.10 each per month |
| SNS email | first 1,000 per month free |
| AWS Budgets monitoring | free |

| Scenario (estimate, not a guaranteed charge) | Monthly |
|---|---|
| Idle (4 alarms) | ≈ $0.40 |
| 1,000 visits | ≈ $0.60 |
| 10,000 visits | ≈ $2.30 |
| API saturated at 20 req/s, 24/7 | ≈ $150 (theoretical ceiling) |
| Amplify static bandwidth | $0.15/GB, **no cap** |

**Budget configuration (synthesized):** USD 5 with alerts at 50% actual, 100% actual and 100% forecast. Status: READY.
- **A budget is an alert, not a spending cap.** Billing data is delayed by hours.
- **The tag filter only works if `Project` is an active cost allocation tag.** That is not confirmed here: the Cost Explorer API is billed per call and was not used. To check for free: Billing console → Cost allocation tags.

**Possible additional costs and limits:**
- **Free tier not counted:** Lambda's free allowance is shared with your other 90 functions, so the estimates assume it is used up.
- **Cold starts are billed:** INIT is billed since Aug 2025.
- **Throttled requests:** not billed for REST APIs per AWS; not stated explicitly for HTTP APIs.
- **CDK assets:** stay in the shared bootstrap bucket after `cdk destroy` (cents).
- **Throttle is best-effort:** AWS calls the limit a target, not a guaranteed ceiling.

## 8. Test results (run 2026-12-10)
| Check | Result |
|---|---|
| Python tests (`pytest`, full local suite) | **89 passed** (1 deprecation warning from the test client) |
| Public-mode tests (`tests/test_public_mode.py`) | **13 passed** |
| Frontend tests (Vitest) | **29 passed** |
| Frontend type check (`tsc -b`) | pass |
| Frontend production build | pass. The 855 kB JS chunk-size warning is unchanged |
| Infrastructure type check | pass |
| `cdk synth` (local) | pass, 21 resources |
| Lambda bundle build | pass: isolated responses identical, 0 secret findings |
| Secret scan: frontend `dist/` | 0 high, 0 medium |
| `pip check` | conflicts only in the locally installed `aws-sam-cli` (not part of the bundle; the bundle uses pinned versions) |

**Bundle handler tests** with HTTP API v2 events and no Adaption, Kaggle, HF or AWS environment variables set: all PASS.

| Check | Result |
|---|---|
| health | 200 |
| `/api/research/analyze` | **503** |
| validate | works |
| `train_v1` rows | **403** |
| `val_v1` rows | **404** |
| `bench_v1` rows | 200 |
| internal report `kaggle-readiness` | 404 |
| `/docs` | 404 |
| foreign origin | no CORS header |
| validation file in bundle | absent |

Earlier tests cover generic 500s (no exception type or traceback), the 1 MB limit and no local paths or account IDs in responses (`tests/test_public_mode.py`).

## 9. Deployment blockers
**None technical.** Deployment waits only for the approvals in §12.

## 10. Recommended remediation (none applied here)
1. **Concurrency:** request quota 1,000 (free, account setting), then set `reservedConcurrency: 5`.
2. **Cost-allocation tag:** confirm `Project` is active, so the budget works.
3. **react-router:** accept the advisories for the demo, given the low exposure; or approve an upgrade to v7.18.3+ as a separate application change with full re-testing.
4. **Housekeeping:** upgrade vitest (dev-only) and `aws-cdk-lib` to 2.278+ (build-time), with tests.
5. **Licensing:** decide on the Adaption downloads that are already public. Either verify Adaption's output terms, or remove them in a normal commit (they remain in history).

## 11. Final deployment checklist
Commands to use **later, after approval**. None were run for this report.

**1. Prerequisites:** Node 22, Python 3.13, AWS CLI v2, `npm ci` in `app/frontend` and `infra`, clean `git status` (except the 5 private files).

**2. Account and region:**
```powershell
aws sts get-caller-identity        # expect the project account, IAM admin user
aws configure get region           # us-east-1
```

**3. CDK bootstrap:**
```powershell
aws ssm get-parameter --name /cdk-bootstrap/hnb659fds/version --region us-east-1   # 32 today; no bootstrap needed
```

**4. Parameters:**
- Context `alertEmail=<address>`.
- After the stack is deployed, `VITE_API_BASE=<ApiUrl output>` for the frontend build.
- No secrets are required.

**5-6. Tests, bundle and backend:**
```powershell
python -m pytest -q
cd app/frontend; npx vitest run; npx tsc -b; cd ../..
python scripts/build_lambda_bundle.py
cd infra
npx cdk diff threadmind-demo -c alertEmail=<address>        # uploads the template to the bootstrap bucket
npx cdk deploy threadmind-demo -c alertEmail=<address> --require-approval never
cd ..
```

**7. API verification:**
```powershell
curl.exe -s <ApiUrl>/api/health
curl.exe -s -o NUL -w "%{http_code}" -X POST -H "content-type: application/json" -d "{\"records\":[]}" <ApiUrl>/api/research/analyze   # 422 or 503
curl.exe -s -o NUL -w "%{http_code}" <ApiUrl>/api/datasets/train_v1/rows                       # 403
curl.exe -s -D - -o NUL -H "Origin: https://evil.example" <ApiUrl>/api/health                  # no Access-Control-Allow-Origin
```

**8. Amplify deployment:**
```powershell
$env:VITE_API_BASE = "<ApiUrl>"
cd app/frontend; npx vite build; cd ../..
python scripts/secret_scan.py --dir app/frontend/dist
Compress-Archive -Path app/frontend/dist/* -DestinationPath build/web.zip -Force
$d = aws amplify create-deployment --app-id <AmplifyAppId> --branch-name main --output json | ConvertFrom-Json
Invoke-WebRequest -Method Put -Uri $d.zipUploadUrl -InFile build/web.zip -ContentType application/zip
aws amplify start-deployment --app-id <AmplifyAppId> --branch-name main --job-id $d.jobId
```

**9. Smoke tests:**
```powershell
$env:THREADMIND_BASE_URL = "<WebUrl>"
python scripts/verify_app_metrics.py      # 15/15 rows
python scripts/app_screenshots.py         # 11 pages, desktop + mobile; only expected 503s in the console
```
Then confirm the SNS subscription email from your inbox.

**10. Monitoring and rollback:**
- Watch the 4 alarms and the budget emails.
- To throttle immediately:
  ```powershell
  aws apigatewayv2 update-stage --api-id <id> --stage-name '$default' --default-route-settings ThrottlingRateLimit=1,ThrottlingBurstLimit=2
  ```
- Frontend rollback: redeploy a previous `build/web.zip` with the same Amplify commands.
- Backend rollback: check out the previous commit, rebuild the bundle and run `cdk deploy`.

**11. Cleanup:**
```powershell
cd infra; npx cdk destroy threadmind-demo
aws cloudformation describe-stacks --stack-name threadmind-demo --region us-east-1   # expect "does not exist"
aws amplify list-apps --region us-east-1                                             # threadmind-demo-web gone
```

## 12. Decisions that need your approval before deployment
1. **Approve the deployment itself:** `cdk deploy` of `threadmind-demo` in us-east-1, the Amplify upload, and the estimated costs.
2. **Alert email** for the budget and alarms.
3. **Lambda concurrency:** deploy with the shared quota of 10 as is, or first request the quota increase and then reserve 5.
4. **react-router advisories:** accept them for the demo, or approve a v7 upgrade first.
5. **Cost-allocation tag `Project`:** confirm it is active (free console check), or accept that the budget may not filter correctly.
6. **Adaption downloads already in the public repo:** keep them while the terms are verified, or remove them in a normal commit.
7. **Optional housekeeping upgrades:** vitest (dev-only) and `aws-cdk-lib` 2.278+.
