import { afterEach, describe, expect, it, vi } from "vitest";
import { _inFlightForTests, api, ApiError, apiUrl, MAX_IN_FLIGHT, RETRY_DELAYS_MS } from "../lib/api";

afterEach(() => vi.unstubAllGlobals());

describe("api client", () => {
  it("uses relative /api paths when VITE_API_BASE is not set (local dev proxy)", () => {
    expect(apiUrl("/api/health")).toBe("/api/health");
  });

  it("replaces 5xx details with a generic message but keeps the 503 inference notice", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ detail: "Traceback: secret path" }), { status: 500 })));
    await expect(api.health()).rejects.toThrow("The demo API could not complete this request. Please try again.");
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ detail: "Live inference is currently unavailable" }), { status: 503 })));
    const err = await api.analyze([], "threadmind").catch((e) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err.status).toBe(503);
    expect(err.message).toContain("Live inference is currently unavailable");
  });

  it("never has more than MAX_IN_FLIGHT requests open, and releases slots on errors", async () => {
    let open = 0, peak = 0, n = 0;
    vi.stubGlobal("fetch", vi.fn(async () => {
      open++; peak = Math.max(peak, open);
      await new Promise((r) => setTimeout(r, 5));
      open--;
      return (n++ % 3 === 0) ? new Response('{"detail":"x"}', { status: 500 }) : new Response("{}", { status: 200 });
    }));
    const results = await Promise.allSettled(Array.from({ length: 21 }, (_, i) => api.demo(`TM-BENCH-${i}`)));
    expect(results).toHaveLength(21);
    expect(peak).toBeLessThanOrEqual(MAX_IN_FLIGHT);
    expect(peak).toBe(MAX_IN_FLIGHT);
    expect(_inFlightForTests()).toBe(0);
  });

  it("retries 429 with backoff, then explains throttling in plain words", async () => {
    vi.useFakeTimers();
    const f = vi.fn(async () => new Response('{"message":"Too Many Requests"}', { status: 429 }));
    vi.stubGlobal("fetch", f);
    const p = api.snapshot().catch((e) => e);
    await vi.runAllTimersAsync();
    const err = await p;
    expect(f).toHaveBeenCalledTimes(1 + RETRY_DELAYS_MS.length);
    expect(err.message).toContain("receiving many requests");
    vi.useRealTimers();
  });

  it("succeeds when a retry after 429 gets through", async () => {
    vi.useFakeTimers();
    let n = 0;
    vi.stubGlobal("fetch", vi.fn(async () => (n++ === 0 ? new Response("{}", { status: 429 }) : new Response('{"status":"ok"}', { status: 200 }))));
    const p = api.health();
    await vi.runAllTimersAsync();
    expect(await p).toEqual({ status: "ok" });
    vi.useRealTimers();
  });

  it("sends no Content-Type on GET (avoids a CORS preflight) but does on POST", async () => {
    const f = vi.fn(async () => new Response("{}", { status: 200 }));
    vi.stubGlobal("fetch", f);
    await api.health();
    await api.validate({ records: [] });
    const calls = f.mock.calls as unknown as [string, RequestInit][];
    expect(calls[0][1].headers).toBeUndefined();
    expect(calls[1][1].headers).toEqual({ "Content-Type": "application/json" });
    expect(calls[1][1].method).toBe("POST");
  });

  it("retries a network error on GET but never on POST", async () => {
    vi.useFakeTimers();
    const f = vi.fn(async () => { throw new TypeError("Failed to fetch"); });
    vi.stubGlobal("fetch", f);
    const g = api.health().catch((e) => e);
    await vi.runAllTimersAsync();
    expect((await g).status).toBe(0);
    expect(f).toHaveBeenCalledTimes(1 + RETRY_DELAYS_MS.length);
    f.mockClear();
    const p = api.validate({ records: [] }).catch((e) => e);
    await vi.runAllTimersAsync();
    expect((await p).status).toBe(0);
    expect(f).toHaveBeenCalledTimes(1);
    vi.useRealTimers();
  });

  it("does not retry other errors", async () => {
    const f = vi.fn(async () => new Response('{"detail":"Live inference is currently unavailable"}', { status: 503 }));
    vi.stubGlobal("fetch", f);
    await expect(api.analyze([], "threadmind")).rejects.toThrow("Live inference");
    expect(f).toHaveBeenCalledTimes(1);
  });
});
