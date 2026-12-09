import { Badge, Callout, Card, KV, PageHeader } from "../components/ui";
import { API_BASE } from "../lib/api";
import { date } from "../lib/format";
import { useApp } from "../state";

export default function SettingsPage() {
  const { health, snapshot: s } = useApp();
  const q = s?.evaluation.kaggle_quota;
  const publicDemo = !!s?.inference.public_demo;
  return (
    <>
      <PageHeader title="Settings" description="Connection and mode information. No credentials are stored in the frontend." />
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Backend"><KV rows={[["API", API_BASE ? `${API_BASE}/api` : "/api (proxied to the local API in development)"], ["Status", health ? <Badge tone="supported">{health.status ?? "ok"}</Badge> : <Badge tone="error">offline</Badge>],
          ["Inference backend", health ? <Badge tone={health.inference_backend === "configured" ? "supported" : "warning"}>{health.inference_backend}</Badge> : "—"], ["Mode", health?.mode ?? "—"]]} /></Card>
        <Card title="External services (not called by this app)"><KV rows={[["Adaption", "Recorded logs only; credits are never spent from the UI"],
          ["Kaggle", q ? `GPU ${q.used_hours} h used / ${q.total_hours} h (recorded ${date(q.checked_at)}; not read live)` : "—"],
          ["AWS", publicDemo ? "Hosting only: Amplify (site), API Gateway + Lambda (this API). No model, GPU or AI service is called." : "Not used in local development"]]} /></Card>
      </div>
      <div className="mt-4">
        {publicDemo
          ? <Callout tone="info" title="Live inference is disabled in this public demo">The public API has no model attached and cannot start one. Analyze returns HTTP 503 and the app shows recorded outputs from the Kaggle evaluation runs.</Callout>
          : <Callout tone="info" title="Enabling live inference">Register an inference backend in <code>app/backend/threadmind_api/main.py</code> (<code>INFERENCE</code>) that loads Qwen/Qwen3.5-4B@851bf6e8 with the ThreadMind adapter on a GPU. Until then, Analyze returns HTTP 503 and the app shows recorded outputs only.</Callout>}
      </div>
    </>
  );
}
