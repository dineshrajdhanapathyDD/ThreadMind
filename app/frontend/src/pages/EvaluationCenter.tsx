import { FlaskConical } from "lucide-react";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { CompareChart } from "../components/charts";
import { DeltaBadge, MetricTable } from "../components/MetricTable";
import { Badge, Callout, Card, Loading, PageHeader, Select, StatusPill } from "../components/ui";
import { api } from "../lib/api";
import { CATEGORY_LABELS, delta, digitsFor, HEADLINE_METRICS, METRICS, num, shortHash } from "../lib/format";
import { useApp } from "../state";
import type { DemoExample, Snapshot, Stage } from "../types";

type StageKey = "smoke" | "short" | "full";

export function stageCards(stage: Stage, keys: readonly string[] = ["rel_macro_f1", "claim_f1", "schema", "unsupported"]) {
  return keys.map((k) => {
    const m = METRICS.find((x) => x.key === k)!;
    const baseline = stage.baseline.available ? stage.baseline.metrics?.[k] ?? null : null;
    const threadmind = stage.threadmind.available ? stage.threadmind.metrics?.[k] ?? null : null;
    return { key: k, label: m.label, higher: m.higher, baseline, threadmind, delta: delta(baseline, threadmind, m.higher) };
  });
}

/** Before/after card for one metric: baseline and ThreadMind side by side with the difference. */
function CompareCard({ c, n, digits = digitsFor(c.key) }: { c: ReturnType<typeof stageCards>[number]; n?: number; digits?: number }) {
  return (
    <div className="rounded-xl border border-slate-800/80 bg-slate-900/60 p-3">
      <div className="text-xs text-slate-400">{c.label}{!c.higher && <span className="ml-1 text-[10px] text-slate-500">(lower is better)</span>}</div>
      <div className="mt-2 grid grid-cols-2 gap-2">
        <div><div className="text-[10px] uppercase tracking-wide text-slate-500">Baseline</div><div className="font-mono text-lg text-slate-300">{num(c.baseline, digits)}</div></div>
        <div><div className="text-[10px] uppercase tracking-wide text-violet-400">ThreadMind</div><div className="font-mono text-lg text-violet-200">{c.threadmind === null ? "n/a" : num(c.threadmind, digits)}</div></div>
      </div>
      <div className="mt-1 flex items-center justify-between text-xs"><DeltaBadge value={c.delta.value} better={c.delta.better} digits={digits} />{n ? <span className="text-slate-500">n = {n}</span> : null}</div>
    </div>
  );
}

function RemainingErrorsCard({ ev, onOpen, demoIds }: { ev: Snapshot["evaluation"]; onOpen: (id: string) => void; demoIds: Set<string> }) {
  const re = ev.remaining_errors;
  const c = ev.full_error_counts;
  return (
    <Card title="Remaining errors (200-example stage)" subtitle="ThreadMind errors that remain after training; baseline shown for contrast" className="mt-4">
      {c && <div className="mb-4 grid grid-cols-1 gap-2 text-center text-xs sm:grid-cols-3">
        {[["Evidence-status errors", "status_errors"], ["Examples with relationship errors", "examples_with_rel_errors"], ["Examples with schema errors", "examples_with_schema_errors"]].map(([l, k]) => (
          <div key={k} className="rounded-lg bg-slate-950/50 p-2"><div className="text-slate-400">{l}</div><div className="mt-1 font-mono text-sm"><span className="text-slate-400">{c[`baseline_${k}`]}</span> → <span className="text-violet-300">{c[`threadmind_${k}`]}</span></div></div>))}
      </div>}
      {!re ? <p className="text-sm text-slate-400">Error analysis file not found (run scripts/analyze_remaining_errors.py).</p> : (
        <>
          <ul className="space-y-3" aria-label="Remaining error groups">
            {re.groups.map((g) => (
              <li key={g.id} className="rounded-lg border border-slate-800 bg-slate-950/40 p-3">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-xs text-slate-500">{g.id}</span>
                  <span className="text-sm font-semibold text-slate-100">{g.title}</span>
                  <Badge tone={g.priority === "highest" ? "error" : g.priority === "high" ? "warning" : "planned"}>{g.priority}</Badge>
                </div>
                <div className="mt-1 text-sm text-violet-200">{g.count}</div>
                <div className="text-xs text-slate-400">{g.baseline}</div>
                <p className="mt-1 text-[13px] text-slate-300">{g.detail}</p>
                {g.examples.length > 0 && <div className="mt-2 flex flex-wrap gap-1.5">{g.examples.map((id) => demoIds.has(id)
                  ? <button key={id} className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[11px] text-blue-300 hover:underline" onClick={() => onOpen(id)} title="Open recorded outputs in the Evidence Explorer">{id}</button>
                  : <span key={id} className="rounded bg-slate-800/60 px-1.5 py-0.5 font-mono text-[11px] text-slate-400">{id}</span>)}</div>}
              </li>))}
          </ul>
          <div className="mt-3 space-y-1 text-xs text-slate-400">
            <p><span className="text-slate-300">Gold evidence-status rule:</span> {re.gold_status_rule}.</p>
            <p><span className="text-slate-300">Hypothesis (not proven):</span> {re.hypothesis}</p>
            <p>Source: <span className="font-mono">{re.source}</span> · full write-up <span className="font-mono">{re.report}</span> (Reports & Releases). Highlighted IDs open in the Evidence Explorer; others are not in the 20-example demo set.</p>
          </div>
        </>)}
    </Card>
  );
}

export default function EvaluationCenter() {
  const { snapshot: s, loadDemo } = useApp();
  const nav = useNavigate();
  const [picked, setPicked] = useState<StageKey | null>(null);
  const [catMetric, setCatMetric] = useState("claim_f1");
  const [examples, setExamples] = useState<DemoExample[] | null>(null);
  useEffect(() => {
    api.demoList().then((l) => Promise.all(l.map((e) => api.demo(e.example_id)))).then(setExamples).catch(() => setExamples([]));
  }, []);
  if (!s) return <Loading />;
  const ev = s.evaluation;
  const stageKey: StageKey = picked ?? ev.default_stage ?? "short";
  const stage = ev.stages[stageKey];
  const n = stage.baseline.examples;
  const cats = Object.keys(stage.baseline.by_category ?? {});
  const catData = cats.map((c) => ({ name: CATEGORY_LABELS[c] ?? c, baseline: stage.baseline.by_category?.[c]?.[catMetric] ?? null,
                                      threadmind: stage.threadmind.available ? stage.threadmind.by_category?.[c]?.[catMetric] ?? null : null }));
  const runs = ev.runs.filter((r) => r.stage === stageKey);
  const demoIds = new Set((examples ?? []).map((e) => e.example_id));
  const open = async (id: string) => { await loadDemo(id, "threadmind"); nav("/evidence"); };
  const historical = stageKey !== "full";
  return (
    <>
      <PageHeader title="Evaluation Center" description="Baseline Qwen3.5-4B vs ThreadMind LoRA v1 on the held-out synthetic benchmark, scored by the same metrics module. Each stage is reported only for the examples it actually ran."
        actions={<Select label="Evaluation" value={stageKey} onChange={(v) => setPicked(v as StageKey)} options={(["full", "short", "smoke"] as const).map((k) => ({ value: k, label: ev.stage_labels[k] }))} />} />
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <Badge tone="warning"><FlaskConical size={12} />Synthetic benchmark</Badge>
        <span className="text-xs text-slate-400">Results are not evidence of performance on real research documents.</span>
      </div>
      {stageKey === "smoke" && <div className="mb-4"><Callout tone="warning" title="Historical: functional smoke test">5 examples. Not benchmark performance.</Callout></div>}
      {stageKey === "short" && <div className="mb-4"><Callout tone="info" title="Historical 20-example evaluation">4 examples per category. Kept for the record; the 200-example evaluation is the current result. These numbers are not combined with the 200-example results.</Callout></div>}
      {stageKey === "full" && !stage.threadmind.available && (
        <div className="mb-4"><Callout tone="info" title="ThreadMind 200-example results not available">No comparison is shown. 20-example results are not substituted.</Callout></div>)}
      <div className="mb-4 flex flex-wrap gap-2">{runs.map((r) => <span key={r.key} className="flex items-center gap-2 rounded-lg border border-slate-800 px-3 py-1.5 text-xs text-slate-300">{r.label}<StatusPill status={r.status} /></span>)}</div>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-4" data-testid="metric-cards">
        {stageCards(stage, historical ? undefined : HEADLINE_METRICS).map((c) => <CompareCard key={c.key} c={c} n={n} />)}
        {!historical && stage.threadmind.available && (
          <CompareCard n={n} digits={1} c={{ key: "secs", label: "Mean seconds per example", higher: false,
            baseline: stage.baseline.runtime?.mean_seconds ?? null, threadmind: stage.threadmind.runtime?.mean_seconds ?? null,
            delta: delta(stage.baseline.runtime?.mean_seconds, stage.threadmind.runtime?.mean_seconds, false) }} />)}
      </div>
      <div className="mt-4 grid gap-4 xl:grid-cols-2">
        <Card title="All metrics" subtitle={`Baseline vs ThreadMind · n = ${n ?? "—"} per model`}><MetricTable stage={stage} /></Card>
        <Card title="Metric comparison">
          <CompareChart data={METRICS.filter((m) => m.higher).map((m) => ({ name: m.label.replace("Evidence attribution", "Attribution").replace("Relationship", "Rel.").replace(" (recall)", ""), baseline: stage.baseline.metrics?.[m.key] ?? null, threadmind: stage.threadmind.available ? stage.threadmind.metrics?.[m.key] ?? null : null }))} />
        </Card>
      </div>
      <Card title="Category-level comparison" className="mt-4" actions={<Select label="Metric" value={catMetric} onChange={setCatMetric} options={METRICS.filter((m) => m.key !== "rel_macro_f1").map((m) => ({ value: m.key, label: m.label }))} />}>
        <CompareChart data={catData} height={280} />
        <p className="text-[11px] text-slate-500">{stageKey === "short" ? "4 examples per category." : stageKey === "full" ? "40 examples per category." : "1 example per category."}</p>
      </Card>
      {!historical && <RemainingErrorsCard ev={ev} onOpen={open} demoIds={demoIds} />}
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card title="Inference performance" subtitle="Kaggle T4, fp16, greedy, batch 1">
          <table className="w-full text-sm"><thead><tr className="text-left text-xs text-slate-400"><th className="pb-2" /><th className="pb-2">Baseline</th><th className="pb-2">ThreadMind</th></tr></thead>
            <tbody>{([["Mean seconds / example", "mean_seconds"], ["Mean tokens / second", "mean_tokens_per_second"], ["Mean output tokens", "mean_output_tokens"], ["Hit 2,048-token limit", "hit_max_tokens"]] as const).map(([l, k]) => (
              <tr key={k} className="border-t border-slate-800"><td className="py-2 text-slate-300">{l}</td><td className="font-mono">{(stage.baseline.runtime as any)?.[k] ?? "—"}</td><td className="font-mono">{stage.threadmind.available ? (stage.threadmind.runtime as any)?.[k] ?? "—" : "n/a"}</td></tr>))}
              <tr className="border-t border-slate-800"><td className="py-2 text-slate-300">Outputs SHA-256</td><td className="font-mono text-xs">{shortHash(stage.baseline.outputs_sha256)}</td><td className="font-mono text-xs">{shortHash(stage.threadmind.outputs_sha256)}</td></tr>
            </tbody></table>
        </Card>
        {historical ? (
          <Card title="Error analysis (20-example stage, historical)">
            {ev.short_error_counts && <div className="mb-3 grid grid-cols-3 gap-2 text-center text-xs">
              {[["Evidence-status errors", "status_errors"], ["Examples with relationship errors", "examples_with_rel_errors"], ["Examples with schema errors", "examples_with_schema_errors"]].map(([l, k]) => (
                <div key={k} className="rounded-lg bg-slate-950/50 p-2"><div className="text-slate-400">{l}</div><div className="mt-1 font-mono text-sm"><span className="text-slate-400">{ev.short_error_counts![`baseline_${k}`]}</span> → <span className="text-violet-300">{ev.short_error_counts![`threadmind_${k}`]}</span></div></div>))}
            </div>}
            <ul className="space-y-2 text-sm">{ev.failure_examples.map((f) => (
              <li key={f.example_id}><button className="font-mono text-blue-300 hover:underline" onClick={() => open(f.example_id)}>{f.example_id}</button> <span className="text-slate-300">{f.summary}</span></li>))}</ul>
          </Card>
        ) : (
          <Card title="Methodology">
            {ev.methodology ? <dl className="space-y-2 text-sm">{Object.entries(ev.methodology).map(([k, v]) => (
              <div key={k}><dt className="text-xs uppercase tracking-wide text-slate-500">{k}</dt><dd className="text-slate-300">{v}</dd></div>))}</dl>
              : <p className="text-sm text-slate-400">Not available.</p>}
          </Card>)}
      </div>
      {!historical && ev.limitations && (
        <Card title="Known limitations" className="mt-4">
          <ul className="list-disc space-y-1 pl-5 text-sm text-slate-300">{ev.limitations.map((l) => <li key={l}>{l}</li>)}</ul>
        </Card>)}
      {stageKey === "short" && (
        <Card title="Example-by-example (20-example stage, historical)" subtitle="Recorded outputs; open an example in the Evidence Explorer" className="mt-4">
          {!examples ? <Loading /> : (
            <div className="overflow-x-auto"><table className="w-full text-sm" aria-label="Per-example comparison">
              <thead><tr className="text-left text-xs text-slate-400"><th className="pb-2">Example</th><th className="pb-2">Category</th><th className="pb-2">Baseline schema / rel. errors / status errors</th><th className="pb-2">ThreadMind schema / rel. errors / status errors</th></tr></thead>
              <tbody>{examples.map((e) => {
                const a = e.analysis ?? {};
                const cell = (x: any) => x ? <span className="font-mono text-xs">{x.schema_errors?.length ? <Badge tone="error">schema</Badge> : <Badge tone="supported">ok</Badge>} {(x.rel_missing?.length ?? 0) + (x.rel_extra?.length ?? 0)} / {x.status_errors?.length ?? 0}</span> : "—";
                return <tr key={e.example_id} className="border-t border-slate-800"><td className="py-2"><button className="font-mono text-blue-300 hover:underline" onClick={() => open(e.example_id)}>{e.example_id}</button></td>
                  <td className="text-xs text-slate-300">{CATEGORY_LABELS[e.category]}</td><td>{cell(a.baseline)}</td><td>{cell(a.threadmind)}</td></tr>;
              })}</tbody></table></div>)}
        </Card>)}
      <div className="mt-4 space-y-2">{ev.caveats.map((c, i) => <Callout key={i} tone={i === 0 ? "warning" : "info"}>{c}</Callout>)}</div>
    </>
  );
}
