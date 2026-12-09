import * as path from "path";
import * as fs from "fs";
import * as cdk from "aws-cdk-lib";
import { Construct } from "constructs";
import * as amplify from "aws-cdk-lib/aws-amplify";
import * as apigw from "aws-cdk-lib/aws-apigatewayv2";
import * as budgets from "aws-cdk-lib/aws-budgets";
import * as cloudwatch from "aws-cdk-lib/aws-cloudwatch";
import * as cwActions from "aws-cdk-lib/aws-cloudwatch-actions";
import * as sns from "aws-cdk-lib/aws-sns";
import * as subs from "aws-cdk-lib/aws-sns-subscriptions";
import { HttpLambdaIntegration } from "aws-cdk-lib/aws-apigatewayv2-integrations";
import * as iam from "aws-cdk-lib/aws-iam";
import * as lambda from "aws-cdk-lib/aws-lambda";
import * as logs from "aws-cdk-lib/aws-logs";

export interface ThreadMindDemoProps extends cdk.StackProps {
  throttleRateLimit: number;
  throttleBurstLimit: number;
  /** Lambda reserved concurrency. Leave undefined in accounts whose concurrency limit is below 100 + this value. */
  reservedConcurrency?: number;
  logRetentionDays: number;
  /** Recipient of budget and alarm emails (passed with -c alertEmail=...; not stored in the repository). */
  alertEmail: string;
  /** Monthly budget in USD for resources tagged Project=threadmind. */
  budgetLimitUsd: number;
}

const RETENTION: Record<number, logs.RetentionDays> = {
  7: logs.RetentionDays.ONE_WEEK, 14: logs.RetentionDays.TWO_WEEKS, 30: logs.RetentionDays.ONE_MONTH,
};

/**
 * Public demo of ThreadMind: static frontend on Amplify Hosting (manual deployment, no Git connection),
 * FastAPI on Lambda behind an HTTP API. The Lambda role can only write its own logs; there is no path to a
 * model, GPU, Adaption or Kaggle. The frontend zip is uploaded separately with `aws amplify create-deployment`.
 */
export class ThreadMindDemoStack extends cdk.Stack {
  constructor(scope: Construct, id: string, props: ThreadMindDemoProps) {
    super(scope, id, props);
    const bundle = path.resolve(__dirname, "../../build/lambda");
    if (!fs.existsSync(path.join(bundle, "lambda_entry.py"))) {
      throw new Error("build/lambda is missing. Run: python scripts/build_lambda_bundle.py");
    }
    const retention = RETENTION[props.logRetentionDays] ?? logs.RetentionDays.TWO_WEEKS;

    // ---------------------------------------------------------------- frontend hosting (Amplify)
    const csp = [
      "default-src 'self'", "script-src 'self'", "style-src 'self' 'unsafe-inline'", "img-src 'self' data:",
      "font-src 'self' data:", `connect-src 'self' https://*.execute-api.${this.region}.amazonaws.com`,
      "frame-ancestors 'none'", "base-uri 'self'", "form-action 'self'", "object-src 'none'",
    ].join("; ");
    const customHeaders = [
      "customHeaders:",
      "  - pattern: '**'",
      "    headers:",
      `      - key: 'Content-Security-Policy'\n        value: "${csp}"`,
      "      - key: 'Strict-Transport-Security'\n        value: 'max-age=31536000; includeSubDomains'",
      "      - key: 'X-Content-Type-Options'\n        value: 'nosniff'",
      "      - key: 'X-Frame-Options'\n        value: 'DENY'",
      "      - key: 'Referrer-Policy'\n        value: 'strict-origin-when-cross-origin'",
      "      - key: 'Permissions-Policy'\n        value: 'camera=(), microphone=(), geolocation=()'",
    ].join("\n");
    const web = new amplify.CfnApp(this, "Web", {
      name: "threadmind-demo-web",
      description: "ThreadMind public demo frontend (manual deployments of the Vite build)",
      platform: "WEB",
      customHeaders,
      customRules: [
        // React Router: serve index.html for app routes; real files (js, css, svg, ...) are served as-is.
        { source: "</^[^.]+$|\\.(?!(css|gif|ico|jpg|jpeg|js|png|txt|svg|woff|woff2|ttf|map|json|webp|md)$)([^.]+$)/>",
          target: "/index.html", status: "200" },
      ],
    });
    const branch = new amplify.CfnBranch(this, "WebMain", {
      appId: web.attrAppId, branchName: "main", stage: "PRODUCTION", enableAutoBuild: false,
      description: "Production branch (manual deployments)",
    });
    const webOrigin = `https://main.${web.attrDefaultDomain}`;

    // ---------------------------------------------------------------- backend (Lambda)
    const fnName = "threadmind-demo-api";
    const fnLogs = new logs.LogGroup(this, "ApiFunctionLogs", {
      logGroupName: `/aws/lambda/${fnName}`, retention, removalPolicy: cdk.RemovalPolicy.DESTROY,
    });
    const role = new iam.Role(this, "ApiFunctionRole", {
      roleName: "threadmind-demo-api-role",
      description: "ThreadMind demo API: write own logs only",
      assumedBy: new iam.ServicePrincipal("lambda.amazonaws.com"),
    });
    role.addToPolicy(new iam.PolicyStatement({
      sid: "WriteOwnLogs",
      actions: ["logs:CreateLogStream", "logs:PutLogEvents"],
      resources: [`${fnLogs.logGroupArn}:*`],
    }));
    const fn = new lambda.Function(this, "ApiFunction", {
      functionName: fnName,
      description: "ThreadMind public demo API (FastAPI via Mangum); recorded artifacts only, no inference",
      runtime: lambda.Runtime.PYTHON_3_13,
      architecture: lambda.Architecture.ARM_64,
      handler: "lambda_entry.handler",
      code: lambda.Code.fromAsset(bundle),
      memorySize: 512,
      timeout: cdk.Duration.seconds(15),
      role,
      logGroup: fnLogs,
      reservedConcurrentExecutions: props.reservedConcurrency,
      environment: {
        THREADMIND_PUBLIC: "1",
        ALLOWED_ORIGINS: webOrigin,
        MAX_BODY_BYTES: "1048576",
      },
    });

    // ---------------------------------------------------------------- HTTP API
    const api = new apigw.HttpApi(this, "Api", {
      apiName: "threadmind-demo-api",
      description: "ThreadMind public demo API",
      createDefaultStage: true,
      corsPreflight: {
        allowOrigins: [webOrigin],
        allowMethods: [apigw.CorsHttpMethod.GET, apigw.CorsHttpMethod.POST],
        allowHeaders: ["content-type"],
        allowCredentials: false,
        maxAge: cdk.Duration.minutes(10),
      },
    });
    api.addRoutes({
      path: "/api/{proxy+}",
      methods: [apigw.HttpMethod.GET, apigw.HttpMethod.POST],
      integration: new HttpLambdaIntegration("ApiIntegration", fn, { payloadFormatVersion: apigw.PayloadFormatVersion.VERSION_2_0 }),
    });
    const accessLogs = new logs.LogGroup(this, "ApiAccessLogs", {
      logGroupName: "/aws/apigateway/threadmind-demo-api", retention, removalPolicy: cdk.RemovalPolicy.DESTROY,
    });
    const stage = api.defaultStage!.node.defaultChild as apigw.CfnStage;
    stage.defaultRouteSettings = {
      throttlingRateLimit: props.throttleRateLimit,
      throttlingBurstLimit: props.throttleBurstLimit,
      detailedMetricsEnabled: false,
    };
    stage.accessLogSettings = {
      destinationArn: accessLogs.logGroupArn,
      format: JSON.stringify({
        requestId: "$context.requestId", ip: "$context.identity.sourceIp", time: "$context.requestTime",
        method: "$context.httpMethod", path: "$context.path", status: "$context.status",
        latencyMs: "$context.responseLatency", error: "$context.error.message",
        errorType: "$context.error.responseType", integrationStatus: "$context.integration.status",
        integrationError: "$context.integrationErrorMessage",
      }),
    };

    // ---------------------------------------------------------------- cost guard: AWS Budgets (monitoring only)
    // Filters on the cost allocation tag Project=threadmind (the same key the existing warfix-dev-monthly budget
    // uses). Credits and refunds are EXCLUDED so the alert reflects real usage even while credits cover the bill.
    // A budget is an alert, not a spending cap.
    const subscribers = [{ subscriptionType: "EMAIL", address: props.alertEmail }];
    new budgets.CfnBudget(this, "MonthlyBudget", {
      budget: {
        budgetName: "threadmind-demo-monthly",
        budgetType: "COST",
        timeUnit: "MONTHLY",
        budgetLimit: { amount: props.budgetLimitUsd, unit: "USD" },
        costFilters: { TagKeyValue: ["user:Project$threadmind"] },
        costTypes: { includeCredit: false, includeRefund: false, includeTax: true, includeSupport: false,
                     includeSubscription: true, includeRecurring: true, includeOtherSubscription: true,
                     includeDiscount: true, includeUpfront: true, useBlended: false, useAmortized: false },
      },
      notificationsWithSubscribers: [
        { notification: { notificationType: "ACTUAL", comparisonOperator: "GREATER_THAN", threshold: 50, thresholdType: "PERCENTAGE" }, subscribers },
        { notification: { notificationType: "ACTUAL", comparisonOperator: "GREATER_THAN", threshold: 100, thresholdType: "PERCENTAGE" }, subscribers },
        { notification: { notificationType: "FORECASTED", comparisonOperator: "GREATER_THAN", threshold: 100, thresholdType: "PERCENTAGE" }, subscribers },
      ],
    });

    // ---------------------------------------------------------------- operational alarms -> email
    const topic = new sns.Topic(this, "AlarmTopic", { topicName: "threadmind-demo-alarms", displayName: "ThreadMind demo alarms" });
    topic.addSubscription(new subs.EmailSubscription(props.alertEmail));
    const notify = new cwActions.SnsAction(topic);
    const alarm = (id: string, a: cloudwatch.AlarmProps) => {
      const x = new cloudwatch.Alarm(this, id, { treatMissingData: cloudwatch.TreatMissingData.NOT_BREACHING, ...a });
      x.addAlarmAction(notify);
      x.addOkAction(notify);
      return x;
    };
    const fiveMin = cdk.Duration.minutes(5);
    alarm("LambdaThrottlesAlarm", {
      alarmName: "threadmind-demo-lambda-throttles",
      alarmDescription: "ThreadMind API invocations rejected by Lambda for lack of concurrency (account quota is 10, shared).",
      metric: fn.metricThrottles({ period: fiveMin, statistic: "Sum" }),
      threshold: 1, evaluationPeriods: 1, comparisonOperator: cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
    });
    alarm("AccountConcurrencyAlarm", {
      alarmName: "threadmind-demo-account-concurrency-high",
      alarmDescription: "Account-wide Lambda concurrency in us-east-1 reached 8 of 10: every function in the account is close to throttling.",
      metric: new cloudwatch.Metric({ namespace: "AWS/Lambda", metricName: "ConcurrentExecutions", period: cdk.Duration.minutes(1), statistic: "Maximum" }),
      threshold: 8, evaluationPeriods: 1, comparisonOperator: cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
    });
    const apiMetric = (metricName: string) => new cloudwatch.Metric({
      namespace: "AWS/ApiGateway", metricName, period: fiveMin, statistic: "Sum",
      dimensionsMap: { ApiId: api.apiId, Stage: "$default" },
    });
    alarm("Api5xxAlarm", {
      alarmName: "threadmind-demo-api-5xx",
      alarmDescription: "25+ server errors in 5 minutes. Counts Lambda-throttle 500s, application 500s AND the intended 503 from Analyze, so a few Analyze clicks alone stay below the threshold. Check integrationError in the access log.",
      metric: apiMetric("5xx"), threshold: 25, evaluationPeriods: 1,
      comparisonOperator: cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
    });
    alarm("ApiTrafficAlarm", {
      alarmName: "threadmind-demo-api-high-traffic",
      alarmDescription: "More than 30,000 API requests in 1 hour (about 1,200 visits): possible abuse; cost check needed.",
      metric: apiMetric("Count").with({ period: cdk.Duration.hours(1) }), threshold: 30000, evaluationPeriods: 1,
      comparisonOperator: cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
    });

    new cdk.CfnOutput(this, "ApiUrl", { value: api.apiEndpoint, description: "VITE_API_BASE for the frontend build" });
    new cdk.CfnOutput(this, "WebUrl", { value: webOrigin, description: "Public ThreadMind URL" });
    new cdk.CfnOutput(this, "AmplifyAppId", { value: web.attrAppId });
    new cdk.CfnOutput(this, "AmplifyBranch", { value: branch.branchName });
    new cdk.CfnOutput(this, "FunctionName", { value: fn.functionName });
  }
}
