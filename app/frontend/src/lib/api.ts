import type { DemoExample, DemoExampleSummary, Snapshot } from "../types";

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

/** API origin. Empty in local development (Vite proxies /api to :8000); the API Gateway URL in production builds. */
export const API_BASE = String(import.meta.env.VITE_API_BASE ?? "").replace(/\/+$/, "");
export const apiUrl = (path: string) => `${API_BASE}${path}`;

export const UNREACHABLE_MESSAGE = import.meta.env.PROD
  ? "The ThreadMind demo API is not reachable right now. Please try again in a moment."
  : "The ThreadMind API is not reachable. Start it with: uvicorn threadmind_api.main:app --app-dir app/backend --port 8000";

/** At most MAX_IN_FLIGHT API requests per browser tab at a time. Pages such as the Evaluation Center load ~21
 * resources at once; without this one visitor could occupy most of the account's shared Lambda concurrency. */
export const MAX_IN_FLIGHT = 4;
let inFlight = 0;
const waiting: (() => void)[] = [];
async function acquire(): Promise<void> {
  if (inFlight < MAX_IN_FLIGHT) { inFlight++; return; }
  await new Promise<void>((resolve) => waiting.push(resolve));      // slot handed over by release()
}
function release(): void {
  const next = waiting.shift();
  if (next) next(); else inFlight--;
}
export const _inFlightForTests = () => inFlight;

/** Retries after API Gateway throttling (429): up to 3 more attempts with jittered backoff (~0.5 s, 1 s, 2 s). */
export const RETRY_DELAYS_MS = [500, 1000, 2000];
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  for (let attempt = 0; ; attempt++) {
    await acquire();
    try {
      return await send<T>(path, init);
    } catch (e) {
      // 429 = API Gateway throttling. Status 0 on a GET = network error, which is also what the browser reports
      // if a throttled response lacks CORS headers; GETs are read-only, so retrying them is safe.
      const isGet = !init?.method || init.method === "GET";
      const retryable = e instanceof ApiError && (e.status === 429 || (e.status === 0 && isGet));
      if (!retryable || attempt >= RETRY_DELAYS_MS.length) throw e;
    } finally {
      release();                     // free the slot while waiting so other requests can proceed
    }
    await sleep(RETRY_DELAYS_MS[attempt] * (0.75 + Math.random() * 0.5));
  }
}

async function send<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    // Content-Type only when a body is sent: on GETs it would force a CORS preflight (an extra billed request).
    res = await fetch(apiUrl(path), { ...init, headers: init?.body ? { "Content-Type": "application/json" } : undefined });
  } catch {
    throw new ApiError(0, UNREACHABLE_MESSAGE);
  }
  const text = await res.text();
  if (!res.ok) {
    let detail = text;
    try { detail = JSON.parse(text).detail ?? text; } catch { /* plain text */ }
    if (res.status >= 500 && res.status !== 503) detail = "The demo API could not complete this request. Please try again.";
    if (res.status === 429) detail = "The demo is receiving many requests. Please wait a few seconds and try again.";
    throw new ApiError(res.status, typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return (text ? JSON.parse(text) : null) as T;
}

export const api = {
  health: () => request<{ status: string; inference_backend: string; mode: string }>("/api/health"),
  snapshot: () => request<Snapshot>("/api/snapshot"),
  demoList: () => request<DemoExampleSummary[]>("/api/demo/examples"),
  demo: (id: string) => request<DemoExample>(`/api/demo/examples/${encodeURIComponent(id)}`),
  datasetRows: (key: string, p: { offset?: number; limit?: number; category?: string; domain?: string; q?: string }) => {
    const qs = new URLSearchParams();
    Object.entries(p).forEach(([k, v]) => v !== undefined && v !== "" && qs.set(k, String(v)));
    return request<{ total: number; rows: any[] }>(`/api/datasets/${key}/rows?${qs}`);
  },
  validateDataset: (content: string) => request<any>("/api/datasets/validate", { method: "POST", body: JSON.stringify({ content }) }),
  validate: (body: { records?: unknown[]; reconstruction?: unknown }) =>
    request<{ valid: boolean; record_count: number; issues: { level: string; code: string; message: string }[] }>(
      "/api/research/validate", { method: "POST", body: JSON.stringify(body) }),
  analyze: (records: unknown[], model: string) =>
    request<{ job_id: string; status: string }>("/api/research/analyze", { method: "POST", body: JSON.stringify({ records, model }) }),
  reports: () => request<{ key: string; filename: string; title: string; kind: string; available: boolean }[]>("/api/reports"),
};
