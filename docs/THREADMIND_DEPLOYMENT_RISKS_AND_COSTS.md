# ThreadMind public demo: budget, concurrency risk, throttling and cost (pre-deployment)

Prepared 2026-12-10. Nothing in this document has been deployed. Prices come from the AWS Price List API (read 2026-12-09/10) unless marked otherwise. **Estimate** means a modelled number. **Hard limit** means a configured control, and every hard limit below says how hard it actually is.

## 1. AWS Budget alert
| Setting | Value |
|---|---|
| Resource | `AWS::Budgets::Budget` `threadmind-demo-monthly` (in the `threadmind-demo` stack, so `cdk destroy` removes it) |
| Amount | **USD 5 per month** (`budgetLimitUsd` in `infra/cdk.json`). That is about 9× the 1,000-visit estimate and 2× the 10,000-visit estimate below |
| Scope | cost allocation tag `user:Project$threadmind`. CDK puts this tag on every resource in the stack |
| Cost basis | **credits and refunds excluded** (`IncludeCredit: false`). This account's bills are mostly covered by credits, so an alert that counted credits would never fire |
| Alerts | ACTUAL > 50% (USD 2.50), ACTUAL > 100% (USD 5), FORECASTED > 100% |
| Notification | email to the address passed as `-c alertEmail=…` at diff and deploy time. It is not committed to the repo. The diff used the owner's own address; confirm or replace it before deploying |
| Price | free: AWS Budgets monitoring and notifications have no charge (AWS Budgets pricing page). It is not an action-enabled budget |

**Additional resources and permissions:**
- None beyond the stack. Budget emails go straight to the address, with no SNS topic.
- The deploying user needs `budgets:ModifyBudget` and `budgets:ViewBudget`; your admin user has them. No IAM role is created for the budget.

**Limits of a budget:**
1. **It is an alert, not a cap.** AWS does not stop resources when a budget is exceeded.
2. **Billing data is delayed** by hours, and tag-filtered costs only appear once the `Project` tag is an *active* cost allocation tag. Your existing `warfix-dev-monthly` budget filters on `user:Project$warfix`, which suggests the key is active. I didn't confirm it: the Cost Explorer API charges $0.01 per call, so I made none. To check for free, open Billing console → Cost allocation tags → `Project` = Active.
3. **The fast signal is the alarms in section 2**, which react within 1-5 minutes.

## 2. Shared Lambda concurrency risk
**Facts (read 2026-12-09):**
- The us-east-1 Lambda concurrency quota for this account is **10** (`L-B99A9384`; the AWS default is 1,000).
- 90 functions share it, and none has a reservation.
- Lambda allows reservations only up to *unreserved − 100*, so `ThreadMind` cannot reserve any concurrency.

**How much ThreadMind needs (estimate):**
- Concurrency ≈ requests per second × duration.
- **Measured locally** on the bundle: warm requests take 1-20 ms (`/api/snapshot` 1.8 ms, one demo example 20 ms). The cold start is 3.3 s to import plus 0.36 s for the first snapshot. These are not Lambda measurements; arm64 at 512 MB may be slower.
- **Normal use:** at the 20 req/s throttle, warm, that is about 0.4-1 concurrent executions.
- **Cold start:** each new execution environment is busy for about 3.5 s while it starts.
- **Per visitor:** the frontend now sends **at most 4 requests at a time per browser tab** (`MAX_IN_FLIGHT`). One visitor can therefore start at most 4 environments, even on pages that need 21 resources.
- **Worst case:** a script that ignores the frontend and sends up to the burst of 40 at once, while no environment is warm. Lambda then scales to the account limit of 10 for a few seconds, and the excess requests are throttled.

**What happens when the 10 are in use:**

| Who | Effect |
|---|---|
| ThreadMind visitors | Lambda rejects the invocation (`TooManyRequestsException`) before the function runs. API Gateway then returns **HTTP 500 `{"message":"Internal Server Error"}`**. This is according to an AWS re:Post answer; AWS's HTTP API docs don't state it, so it will be checked after deploy in the access log field `integrationError`. The frontend shows "The demo API could not complete this request. Please try again." and does not retry 500s, to avoid adding load |
| Your other Lambda functions in us-east-1 | **Yes, they can be affected**, because the pool is shared. While ThreadMind holds N executions, everything else has 10 − N. Synchronous callers (API- or URL-backed demos) get throttle errors immediately. Asynchronous ones (EventBridge schedules, S3 events) are retried by Lambda for up to 6 hours. It also works the other way: a busy function elsewhere can starve ThreadMind |
| ThreadMind's own data | none; the API is read-only |

**How to see it:**

| Metric | Namespace / dimension | Alarm in the stack |
|---|---|---|
| `Throttles` | AWS/Lambda, `FunctionName=threadmind-demo-api` | `threadmind-demo-lambda-throttles`: Sum ≥ 1 in 5 min |
| `ConcurrentExecutions` (account-wide) | AWS/Lambda, no dimension | `threadmind-demo-account-concurrency-high`: Max ≥ 8 in 1 min (any function's load) |
| `ConcurrentExecutions` (function) | AWS/Lambda, `FunctionName` | none; view in the console |
| `5xx` | AWS/ApiGateway, `ApiId`, `Stage=$default` | `threadmind-demo-api-5xx`: Sum ≥ 25 in 5 min. This includes Lambda-throttle 500s and the intended 503 from Analyze, which is why the threshold is 25 |
| `Count` | AWS/ApiGateway | `threadmind-demo-api-high-traffic`: ≥ 30,000 requests in 1 hour (about 1,100 page tours, or a script) |
| `4xx` | AWS/ApiGateway (429 throttles land here) | none (normal 403/404s make it noisy); view in the console |
| Access log `integrationError`, `errorType`, `status` | `/aws/apigateway/threadmind-demo-api` | distinguishes a Lambda throttle (`Rate Exceeded`) from app errors and API throttling (`THROTTLED`) |

- **Alarm delivery:** SNS topic `threadmind-demo-alarms` with an email subscription. The email has to be **confirmed once** from the inbox after deploy.
- **Alarm cost:** 4 standard alarms × $0.10/month = **$0.40/month**. SNS email is free for the first 1,000 notifications a month.
- **Recommended fix (free, your action):** request the default quota.

  ```
  aws service-quotas request-service-quota-increase --service-code lambda --quota-code L-B99A9384 --desired-value 1000 --region us-east-1
  ```

  When it is granted, set `"reservedConcurrency": 5` in `infra/cdk.json` and redeploy. ThreadMind is then capped at 5 and can no longer affect the other functions. I haven't requested it, because it changes an account setting.

## 3. API Gateway throttling (verified in the synthesized template)
`cdk.out/threadmind-demo.template.json` → `AWS::ApiGatewayV2::Stage` `$default`:
```
"AutoDeploy": true,
"DefaultRouteSettings": { "ThrottlingRateLimit": 20, "ThrottlingBurstLimit": 40, "DetailedMetricsEnabled": false }
"RouteSettings": (none, so no route overrides; the default applies to GET and POST /api/{proxy+})
```

**When requests exceed the rate or burst limit:**
- API Gateway uses a token bucket: a bucket of 40 tokens refilled at 20 per second. A request that finds the bucket empty gets **HTTP 429 `Too Many Requests` from API Gateway itself**, and Lambda is not invoked.
- AWS documents these limits as **targets, not guaranteed ceilings** ("best-effort").
- Throttled requests are reported **not to be billed**. AWS states this for REST APIs, and re:Post answers say the same; I found no explicit statement for HTTP APIs, so treat it as likely, not certain.
- **Account-level limit:** a regional API Gateway limit (default 10,000 req/s) is shared by all your APIs. It is far above this stage limit.

**Unverified detail:** whether the 429 carries CORS headers. If it doesn't, the browser reports a network error instead of 429. The frontend handles both:
- It **retries GETs on 429 and on network errors**, up to 3 more times, after about 0.5 s, 1 s and 2 s with jitter.
- After that it shows "The demo is receiving many requests…" or "…not reachable right now".
- POSTs (Validate, Analyze) are retried only on 429.

**When Lambda throttles:** see section 2. The visitor gets HTTP 500, which is logged and counted in `5xx` and Lambda `Throttles`, and is not retried.

## 4. Cost estimate (rechecked)
**Unit prices** (Price List API):

| Item | Price |
|---|---|
| HTTP API | $1.00 per million requests |
| Lambda requests | $0.20 per million |
| Lambda arm64 compute | $0.0000133334 per GB-s |
| CloudWatch Logs ingestion | $0.50 per GB |
| CloudWatch Logs storage | $0.03 per GB-month |
| Amplify data served | $0.15 per GB |
| Amplify storage | $0.023 per GB-month |
| Amplify build minutes | $0.01 per minute (not used: manual deployment) |
| Internet data transfer out from us-east-1 | $0.09 per GB, first 10 TB beyond the global free tier |
| CloudWatch alarm | $0.10 per alarm-month |
| SNS email | first 1,000 per month free |

**Measured inputs** (local, public mode, gzip on):
- A full tour of every page makes 27 API requests and moves **92 KB of API data**.
- The static site is about 261 KB gzipped on first load.
- The largest public API response is now about 85 KB raw. Benchmark rows are capped at 20 per page, and JSON over 1 KB is gzipped.

**Assumptions (estimates):**
- Lambda billed duration: 50 ms per warm request.
- Cold starts: 4 per visit, each about 3.5 s INIT. AWS has billed INIT for managed runtimes since 1 Aug 2025.
- About 650 bytes of logs per request (Lambda START/END/REPORT plus one access-log line).
- **Lambda free tier:** the always-free 1 M requests and 400,000 GB-s a month apply account-wide and are shared with your other 90 functions. **The table counts it as already used up**, so it shows full price.

| Monthly (estimate) | Idle | 1,000 visits | 10,000 visits |
|---|---|---|---|
| API Gateway requests | $0 | $0.03 | $0.27 |
| Lambda requests | $0 | $0.01 | $0.05 |
| Lambda compute (incl. cold-start INIT) | $0 | $0.10 | $0.99 |
| CloudWatch Logs (ingest + 14-day storage) | $0 | $0.01 | $0.09 |
| Amplify data served (static) | $0 | $0.04 | $0.39 |
| API data transfer out | $0 | $0.01 | $0.08 |
| Alarms (fixed) | $0.40 | $0.40 | $0.40 |
| Budget, SNS email, Amplify storage (0.9 MB) | $0 | $0 | $0 |
| **Total** | **$0.40** | **≈ $0.60** | **≈ $2.30** |

**Hard limits and what they actually cap:**

| Control | Type | What it bounds |
|---|---|---|
| HTTP API throttle 20 req/s, burst 40 | configured; AWS calls it a best-effort target | accepted API requests ≤ about 51.8 M a month. **Theoretical ceiling if saturated 24/7 for a month (estimate):** about $52 API + $10 Lambda requests + $17 compute + $17 logs + about $56 data transfer (20-row pages, gzip) ≈ **$150/month, about $5/day** |
| Account Lambda quota 10 | AWS quota (hard) | ThreadMind concurrency ≤ 10 (shared, see section 2) |
| 1 MB request body, 20 rows per page, 15 s Lambda timeout, 512 MB memory | configured (hard) | per-request size and duration |
| Budget USD 5 | **alert only, not a cap** | nothing; it emails you |
| Alarms | **alert only** | nothing; they email you |
| Amplify static hosting | **no cap** | Static files are served without a request limit. Abuse of static assets costs $0.15/GB with no ceiling. A 261 KB page × 1 M downloads ≈ 261 GB ≈ $39. Behind CloudFront with AWS Shield Standard |

**What to do if an alarm or the budget fires:**
1. **Throttle the API (immediate, reversible):**

   ```
   aws apigatewayv2 update-stage --api-id <id> --stage-name '$default' --default-route-settings ThrottlingRateLimit=1,ThrottlingBurstLimit=2
   ```

2. **Or tear everything down:** `npx cdk destroy threadmind-demo`.

## 5. Changes since the previous review (all local)
- **Budget and alarms:** budget + SNS alarm topic + 4 alarms added to the stack.
- **Access log:** gains `errorType`, `integrationStatus` and `integrationError`.
- **Frontend:**
  - at most 4 API requests in flight per tab;
  - GET retries on 429 or network error;
  - no `Content-Type` header on GETs, so they need no CORS preflight (no extra billed OPTIONS request).
- **Backend (public mode only):** gzip for JSON over 1 KB; at most 20 benchmark rows per page.
- **Account ID in code:** removed from `infra/bin/threadmind.ts`; the account now comes from the active credentials.
