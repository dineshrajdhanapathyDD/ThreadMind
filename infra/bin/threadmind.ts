#!/usr/bin/env node
import * as cdk from "aws-cdk-lib";
import { ThreadMindDemoStack } from "../lib/threadmind-demo-stack";

const app = new cdk.App();
const num = (k: string): number | undefined => {
  const v = app.node.tryGetContext(k);
  return v === null || v === undefined || v === "" ? undefined : Number(v);
};
// The alert email is passed on the command line (-c alertEmail=you@example.com) so it is not committed.
const alertEmail = String(app.node.tryGetContext("alertEmail") ?? "");
if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(alertEmail)) {
  throw new Error("Pass the budget/alarm email: npx cdk diff threadmind-demo -c alertEmail=<address>");
}

new ThreadMindDemoStack(app, "threadmind-demo", {
  env: { account: process.env.CDK_DEFAULT_ACCOUNT, region: "us-east-1" },
  description: "ThreadMind public demo - Amplify Hosting, HTTP API and Lambda (recorded artifacts only, no inference)",
  throttleRateLimit: num("throttleRateLimit") ?? 20,
  throttleBurstLimit: num("throttleBurstLimit") ?? 40,
  reservedConcurrency: num("reservedConcurrency"),
  logRetentionDays: num("logRetentionDays") ?? 14,
  alertEmail,
  budgetLimitUsd: num("budgetLimitUsd") ?? 5,
});

cdk.Tags.of(app).add("Project", "threadmind");
cdk.Tags.of(app).add("Environment", "demo");
cdk.Tags.of(app).add("Owner", "dines");
cdk.Tags.of(app).add("ManagedBy", "cdk");
