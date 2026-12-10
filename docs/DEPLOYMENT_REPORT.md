# ThreadMind public demo: deployment report

**Status: DEPLOYED (2026-12-10).** All acceptance tests passed. It runs in demo mode: live inference is not configured, so `/api/research/analyze` returns 503 by design.

| | |
|---|---|
| Frontend URL | https://main.dlo4jqk5zjy0t.amplifyapp.com |
| API endpoint | https://scgly0va5h.execute-api.us-east-1.amazonaws.com |
| Stack / region | `threadmind-demo`, us-east-1, status CREATE_COMPLETE |
| Stack ARN | `arn:aws:cloudformation:us-east-1:<account-id>:stack/threadmind-demo/b2e55340-f45f-11f1-9585-0e6e49fae827` |
| Deployed | Backend at 2026-12-10 06:05 UTC (`cdk deploy`, 65 s); frontend at 06:10 UTC (Amplify manual deployment, job 1, SUCCEED) |
| Git commit | `80a2154` (`main` = `origin/main` at deploy time); this report and the architecture diagram were committed afterwards |
| Stack tags | `Project=threadmind`, `Environment=demo`, `Owner=dines`, `ManagedBy=cdk` |
| Approval | Explicit user approval was given before `cdk deploy` |

## Resources created (21, plus CDK metadata)
| Type | Name / ID |
|---|---|
| Amplify app + branch | `dlo4jqk5zjy0t`, branch `main`. Manual zip deployment, not Git-connected |
| HTTP API + `$default` stage | `scgly0va5h`, routes `GET /api/{proxy+}` and `POST /api/{proxy+}`, throttle 20 req/s rate and 40 burst |
| API integration + 2 Lambda permissions | Lambda proxy integration, invoke permission limited to this API's routes |
| Lambda function | `threadmind-demo-api`: python3.13, arm64, 512 MB, 15 s, no function URL, no reserved concurrency |
| IAM role + policy | `threadmind-demo-api-role`: logs:CreateLogStream and logs:PutLogEvents on its own log group only |
| Log groups | `/aws/lambda/threadmind-demo-api` and `/aws/apigateway/threadmind-demo-api`, 14-day retention |
| CloudWatch alarms (4) | `threadmind-demo-lambda-throttles`, `-account-concurrency-high`, `-api-5xx`, `-api-high-traffic`. All OK, each with 1 SNS action |
| SNS topic + subscription | `threadmind-demo-alarms` sends email to the owner's address (not published). The subscription was **confirmed** on 2026-12-10 |
| Budget | `threadmind-demo-monthly`: $5/month, filter `user:Project$threadmind` |

`AWS::ApiGateway::Account` and its logging role, which RoadGuard shares, were not touched.

## Deployed artifacts
- **Lambda bundle:** rebuilt with `scripts/build_lambda_bundle.py` just before deploy.
  - 544 files, 14,387,179 bytes.
  - All 44 endpoints returned identical responses when the bundle ran in isolation.
  - No forbidden files; secret scan found 0 high and 0 medium.
  - Training, synthetic and validation rows are excluded.
- **Frontend:** built with `VITE_API_BASE` set to the API URL.
  - 4 files, 908,180 bytes; secret scan found 0 high and 0 medium.
  - Zipped with forward-slash entry paths.

## Acceptance tests (live)
| Test | Result |
|---|---|
| `GET /api/health` | 200 PASS |
| `POST /api/research/analyze`, 3 valid records | 503 PASS (inference not configured) |
| `POST /api/research/analyze`, empty records | 422 PASS |
| `GET /api/datasets/train_v1/rows` | 403 PASS |
| `GET /api/datasets/val_v1/rows` | 404 PASS |
| `GET /api/reports/kaggle-readiness` | 404 PASS |
| `GET /docs` | 404 PASS |
| CORS, `Origin: https://evil.example` | no `Access-Control-Allow-Origin` header, PASS |
| CORS, Amplify origin | `Access-Control-Allow-Origin` returns the Amplify origin, PASS |
| `scripts/verify_app_metrics.py` against WebUrl | 15/15 rows, 0 mismatches, PASS |
| `scripts/app_screenshots.py` | 12 desktop and 11 mobile screenshots of the 11 pages saved. The only console errors were 2 expected 503s on `/research`, PASS |
| SPA deep link `/evaluation` | 200 serving `index.html`, PASS |
| HTTP to HTTPS | 301 redirect, PASS |
| Security headers | CSP (`connect-src` limited to execute-api us-east-1, `frame-ancestors 'none'`), HSTS for 1 year, `nosniff`, `X-Frame-Options: DENY`, `strict-origin-when-cross-origin`, PASS |
| Lambda logs after tests | 0 ERROR/Traceback/Exception events; warm invocations took 3 to 28 ms, max memory 107 MB of 512 MB |

## Monitoring and budget status
- **Alarms:** all 4 are OK.
- **Email alerts:** the SNS email subscription for the owner's address is confirmed (subscription `e3a60112-8fe6-4399-b6b5-08defa3e1f2a`), so alarm emails will be delivered.
- **Budget:** $5/month with emails at ACTUAL >50%, ACTUAL >100% and FORECASTED >100%.
  - The `Project` cost allocation tag was activated on 2026-12-10 at 05:57 UTC.
  - Tagged costs can take up to 24 hours to appear in the budget.

## Concurrency (Option B, accepted risk)
- The function uses the account's shared concurrency limit of **10**, with 10 unreserved.
- The quota increase to 1,000 (`L-B99A9384`) is still open: request `ce44080d15e94be19d3fe47ec6dcf21fsBSOqud3`, Support case `179688171700874`.
- Until the quota is raised, a traffic spike or another function in this account can throttle the demo. The `lambda-throttles` and `account-concurrency-high` alarms will report it.
- **When the quota is at least 105:**
  1. Set `"reservedConcurrency": 5` in `infra/cdk.json`.
  2. Run `cdk diff` and get approval.
  3. Redeploy.

To check the quota request:
```
aws service-quotas get-requested-service-quota-change --request-id ce44080d15e94be19d3fe47ec6dcf21fsBSOqud3 --region us-east-1
```

## Known accepted issues
- React Router stays at 6.30.6, which has 4 published advisories and no fix in 6.x. Exposure is limited: the routes are hard-coded and the app uses no SSR, data router or `redirect()`. No v7 migration was done.
- Vite warns about an 855 kB JavaScript chunk. This is a performance note, not a security issue.

## Cost
- **Estimates:** about $0.40/month idle, about $0.60 for 1,000 visits, about $2.30 for 10,000 visits.
- **Ceiling:** about $150/month if the API is saturated, bounded by the throttle and concurrency.
- **Amplify data transfer:** $0.15/GB, not capped.
- **Spent before deploy:** $0.01 for one Cost Explorer call.

## Operations
Emergency throttle:
```
aws apigatewayv2 update-stage --api-id scgly0va5h --stage-name '$default' --default-route-settings ThrottlingRateLimit=1,ThrottlingBurstLimit=2
```
Frontend redeploy: rebuild with `VITE_API_BASE=https://scgly0va5h.execute-api.us-east-1.amazonaws.com`, zip `app/frontend/dist` with forward-slash paths, then run `aws amplify create-deployment` and `start-deployment` against app `dlo4jqk5zjy0t`, branch `main`.

## Rollback
```
cd infra && npx cdk destroy threadmind-demo
```
This removes all the resources listed above, including the Amplify app and the budget. The `Project` tag activation and the quota request are account settings and stay in place.
