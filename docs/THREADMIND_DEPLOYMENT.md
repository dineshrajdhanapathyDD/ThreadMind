# ThreadMind public demo: deployment guide

**Status (2026-12-09):** prepared and verified locally. `cdk diff` has been reviewed; **not deployed**. Nothing has been created in AWS except the CDK diff's uploaded template object (13 kB) in the existing CDK bootstrap bucket. No stack or change set exists.

## Architecture
```
 Browser ──HTTPS──> Amplify Hosting app "threadmind-demo-web", branch main      (static Vite build, SPA rewrite,
                    https://main.<appId>.amplifyapp.com                          CSP/HSTS/nosniff/frame headers)
    │
    └──HTTPS fetch(VITE_API_BASE + /api/...)──> API Gateway HTTP API "threadmind-demo-api"
                                                 $default stage, routes GET|POST /api/{proxy+}
                                                 throttle 20 req/s, burst 40; CORS = Amplify origin only
                                                     │ Lambda proxy (payload v2)
                                                     ▼
                                          Lambda "threadmind-demo-api" (Python 3.13, arm64, 512 MB, 15 s)
                                          FastAPI + Mangum, THREADMIND_PUBLIC=1; role: write own logs only
                                                     │
                                                     ▼
                                          CloudWatch Logs (14 days): /aws/lambda/threadmind-demo-api,
                                                                     /aws/apigateway/threadmind-demo-api
```
- **Region and account:** us-east-1, the account of the active AWS credentials.
- **Stack:** `threadmind-demo` (CDK TypeScript, `infra/`).
- **Tags:** `Project=threadmind`, `Environment=demo`, `Owner=dines`, `ManagedBy=cdk`.

## Resources the stack creates (21 + CDK metadata)
| Logical ID | Type | Name / key settings |
|---|---|---|
| Web | AWS::Amplify::App | `threadmind-demo-web`, platform WEB, SPA rewrite rule, security headers |
| WebMain | AWS::Amplify::Branch | `main`, PRODUCTION, auto-build off (manual deployments) |
| ApiFunctionLogs | AWS::Logs::LogGroup | `/aws/lambda/threadmind-demo-api`, 14 days, deleted with stack |
| ApiFunctionRole | AWS::IAM::Role | `threadmind-demo-api-role`, trusted by `lambda.amazonaws.com` |
| ApiFunctionRole/DefaultPolicy | AWS::IAM::Policy | `logs:CreateLogStream`, `logs:PutLogEvents` on that log group only |
| ApiFunction | AWS::Lambda::Function | `threadmind-demo-api`, python3.13, arm64, 512 MB, 15 s, handler `lambda_entry.handler` |
| Api | AWS::ApiGatewayV2::Api | `threadmind-demo-api`, HTTP, CORS: Amplify origin, GET/POST, header content-type, no credentials, max-age 600 |
| Api/DefaultStage | AWS::ApiGatewayV2::Stage | `$default`, auto-deploy, throttle 20 rps / burst 40, JSON access logs |
| Api/GET and POST /api/{proxy+} | 2 × Route, 2 × Integration | Lambda proxy, payload 2.0 |
| 2 × AWS::Lambda::Permission | | `lambda:InvokeFunction` for `apigateway.amazonaws.com`, limited to this API's `/api/{proxy+}` routes |
| ApiAccessLogs | AWS::Logs::LogGroup | `/aws/apigateway/threadmind-demo-api`, 14 days; JSON fields include `errorType`, `integrationStatus`, `integrationError` |
| MonthlyBudget | AWS::Budgets::Budget | `threadmind-demo-monthly`, USD 5/month, tag `Project=threadmind`, credits excluded; email at ACTUAL >50%, >100%, FORECASTED >100% (free) |
| AlarmTopic + subscription | AWS::SNS::Topic, AWS::SNS::Subscription | `threadmind-demo-alarms`, email (confirm once from the inbox) |
| 4 alarms | AWS::CloudWatch::Alarm | `threadmind-demo-lambda-throttles`, `-account-concurrency-high`, `-api-5xx`, `-api-high-traffic` ($0.10 each per month) |

Budget, concurrency risk, throttling behaviour and the cost model: [THREADMIND_DEPLOYMENT_RISKS_AND_COSTS.md](THREADMIND_DEPLOYMENT_RISKS_AND_COSTS.md).

The stack creates no `AWS::ApiGateway::Account`, so the account-wide RoadGuard logging role is untouched. It also creates no VPC, NAT, database, S3 website, CloudFront distribution or GPU.

## Lambda reserved concurrency
- The account's Lambda concurrency quota in us-east-1 is **10** (Service Quotas `L-B99A9384`, read 2026-12-09; the AWS default is 1,000). Lambda only allows reservations up to *unreserved concurrency − 100*.
- So **no reservation is possible in this account today**. `reservedConcurrency` is left unset, and the function shares the account's 10.
- This still caps the function at 10 concurrent executions. That is lower than the 20 rps × 0.3 s ≈ 6 needed at the throttle ceiling, so the limit doesn't hurt normal use.
- If the quota is raised later (≥ 105), set `"reservedConcurrency": 5` in `infra/cdk.json`.

## Build and deploy commands (run only after approval)
```powershell
# 0. from the repository root
python -m pytest -q
cd app/frontend; npx vitest run; npx tsc -b; cd ../..

# 1. Lambda bundle (allowlisted files + linux/arm64 wheels; verifies and scans itself)
python scripts/build_lambda_bundle.py

# 2. Infrastructure
cd infra
npx cdk diff threadmind-demo -c alertEmail=<your email>
npx cdk deploy threadmind-demo -c alertEmail=<your email> --require-approval never   # outputs ApiUrl, WebUrl, AmplifyAppId
cd ..

# 3. Frontend build against the deployed API, scan, zip
$env:VITE_API_BASE = "<ApiUrl output>"
cd app/frontend; npx vite build; cd ../..
python scripts/secret_scan.py --dir app/frontend/dist
Compress-Archive -Path app/frontend/dist/* -DestinationPath build/web.zip -Force

# 4. Manual Amplify deployment (no Git connection)
$d = aws amplify create-deployment --app-id <AmplifyAppId> --branch-name main --output json | ConvertFrom-Json
Invoke-WebRequest -Method Put -Uri $d.zipUploadUrl -InFile build/web.zip -ContentType application/zip
aws amplify start-deployment --app-id <AmplifyAppId> --branch-name main --job-id $d.jobId

# 5. Verify
$env:THREADMIND_BASE_URL = "<WebUrl output>"; python scripts/verify_app_metrics.py
python scripts/app_screenshots.py
```

## Cleanup
```powershell
cd infra
npx cdk destroy threadmind-demo
```
This deletes the Amplify app (and its hosted files), API, Lambda, role and both log groups. Then confirm the stack is gone and the Amplify app no longer exists:
```powershell
aws cloudformation describe-stacks --stack-name threadmind-demo --region us-east-1
aws amplify list-apps --region us-east-1
```
The first command should report that the stack does not exist; the second should no longer list `threadmind-demo-web`. CDK asset objects stay in the shared CDK bootstrap bucket. This is normal for CDK; they cost cents and are shared with your other stacks.

## Local development (unchanged)
`python -m uvicorn threadmind_api.main:app --app-dir app/backend --port 8000` and `npx vite` in `app/frontend`. Public mode is only active when `THREADMIND_PUBLIC=1`.

To check the production build locally:
1. Start the API on port 8001 with `THREADMIND_PUBLIC=1`.
2. Run `npx vite preview`, which proxies `/api` to port 8001.
