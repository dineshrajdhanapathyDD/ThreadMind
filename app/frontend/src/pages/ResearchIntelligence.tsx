import { CheckCircle2, Play, Upload } from "lucide-react";
import { useMemo, useState } from "react";
import { AnalysisPicker } from "../components/AnalysisPicker";
import { ReconstructionView, SourceBanner } from "../components/Reconstruction";
import { Badge, Button, Callout, Card, Loading, PageHeader, Select } from "../components/ui";
import { api, ApiError } from "../lib/api";
import { parseResearchInput } from "../lib/parse";
import { useApp } from "../state";

const SAMPLE = JSON.stringify({ records: [
  { id: "P001", year: 2019, record_type: "paper_abstract", text: "We compare method A with method B on task accuracy. A reached 81.2% and B 75.0% (averaged over 5 runs)." },
  { id: "P002", year: 2021, record_type: "follow_up_study", text: "Repeating the protocol of P001 in a second setting, A reached 79.8% and B 74.1% over 5 runs." },
  { id: "P003", year: 2022, record_type: "citation_note", text: "This note cites P001 as background but reports no results of its own." },
] }, null, 2);

export default function ResearchIntelligence() {
  const { analysis, setAnalysis, health, snapshot } = useApp();
  const live = health?.inference_backend === "configured";
  const [text, setText] = useState("");
  const [model, setModel] = useState("threadmind");
  const [validation, setValidation] = useState<Awaited<ReturnType<typeof api.validate>> | null>(null);
  const [busy, setBusy] = useState<"validate" | "analyze" | null>(null);
  const [message, setMessage] = useState<{ tone: "error" | "warning" | "info"; text: string } | null>(null);
  const parsed = useMemo(() => (text.trim() ? parseResearchInput(text) : null), [text]);

  async function validate() {
    if (!parsed) return;
    setBusy("validate"); setMessage(null);
    try { setValidation(await api.validate({ records: parsed.records, ...(parsed.reconstruction ? { reconstruction: parsed.reconstruction } : {}) })); }
    catch (e: any) { setMessage({ tone: "error", text: e.message }); }
    finally { setBusy(null); }
  }
  async function analyze() {
    if (!parsed) return;
    setBusy("analyze"); setMessage(null);
    try { const job = await api.analyze(parsed.records, model); setMessage({ tone: "info", text: `Job ${job.job_id} ${job.status}.` }); }
    catch (e: any) { setMessage({ tone: e instanceof ApiError && e.status === 503 ? "warning" : "error", text: e.message }); }
    finally { setBusy(null); }
  }
  function viewImported() {
    if (!parsed?.reconstruction) return;
    setAnalysis({ records: parsed.records, reconstruction: parsed.reconstruction, source: "imported", label: "Imported reconstruction" });
  }

  return (
    <>
      <PageHeader title="Research Intelligence" description="Submit 3–6 research records for reconstruction, or explore recorded model outputs from the evaluation runs." />
      {!live && (
        <div className="mb-4" data-testid="inference-unavailable">
          <Callout tone="warning" title="Live inference is currently unavailable">
            {snapshot?.inference.public_demo ? "This public demo runs without a model. " : ""}
            You can check the format of your own records with Validate, but a submitted document is not analysed by a model.
            The results panel shows recorded outputs from the Kaggle evaluation runs.
          </Callout>
        </div>)}
      <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <Card title="Input records" subtitle="Paste JSON ({records:[…]}, an array, a dataset row, or JSONL) or upload a file. A reconstruction JSON can be included to visualise it."
          actions={<div className="flex gap-2">
            <Button variant="ghost" onClick={() => { setText(SAMPLE); setValidation(null); }}>Load sample</Button>
            <label className="inline-flex cursor-pointer items-center gap-1 rounded-lg border border-slate-700 bg-slate-800/60 px-3 py-1.5 text-sm text-slate-200 hover:bg-slate-800">
              <Upload size={14} />Upload<input type="file" accept=".json,.jsonl" className="hidden" onChange={async (e) => { const f = e.target.files?.[0]; if (f) { setText(await f.text()); setValidation(null); } }} />
            </label></div>}>
          <textarea aria-label="Research records input" value={text} onChange={(e) => { setText(e.target.value); setValidation(null); }} rows={14}
            placeholder='{"records": [{"id": "P001", "text": "…", "year": 2020}, …]}'
            className="w-full rounded-lg border border-slate-700 bg-slate-950 p-3 font-mono text-xs text-slate-200 focus:border-blue-500 focus:outline-none" />
          {parsed && (
            <div className="mt-3 space-y-2 text-sm">
              <div className="flex flex-wrap gap-2"><Badge tone="planned">format: {parsed.format}</Badge><Badge tone={parsed.records.length >= 3 && parsed.records.length <= 6 ? "supported" : "warning"}>{parsed.records.length} records</Badge>
                {parsed.reconstruction && <Badge tone="demo">reconstruction included</Badge>}</div>
              {parsed.errors.map((e, i) => <p key={i} className="text-xs text-rose-300">{e}</p>)}
              <ul className="max-h-40 space-y-1 overflow-auto text-xs">{parsed.records.map((r) => <li key={r.id}><span className="font-mono text-blue-300">{r.id}</span> <span className="text-slate-400">{r.year ?? ""}</span> {r.text.slice(0, 120)}</li>)}</ul>
            </div>)}
          <div className="mt-4 flex flex-wrap items-end gap-3">
            <Select label="Model" value={model} onChange={setModel} options={[{ value: "threadmind", label: "Qwen3.5-4B + ThreadMind LoRA" }, { value: "baseline", label: "Qwen3.5-4B baseline" }]} />
            <Button variant="ghost" onClick={validate} disabled={!parsed || busy !== null}><CheckCircle2 size={14} />{busy === "validate" ? "Validating…" : "Validate"}</Button>
            <Button onClick={analyze} disabled={!parsed || !parsed.records.length || busy !== null}><Play size={14} />{busy === "analyze" ? "Submitting…" : "Analyze"}</Button>
            {parsed?.reconstruction && <Button variant="ghost" onClick={viewImported}>View imported reconstruction</Button>}
          </div>
          {!live && <p className="mt-2 text-[11px] text-slate-500">Live inference is not available; Analyze reports this instead of producing output. Nothing is analysed.</p>}
          {message && <div className="mt-3"><Callout tone={message.tone}>{message.text}</Callout></div>}
          {validation && (
            <div className="mt-3 rounded-lg bg-slate-950/50 p-3 text-sm" data-testid="validation-result">
              <div className="mb-2"><Badge tone={validation.valid ? "supported" : "error"}>{validation.valid ? "valid" : "invalid"}</Badge></div>
              {validation.issues.length ? <ul className="space-y-1 text-xs">{validation.issues.map((i, k) => <li key={k} className={i.level === "error" ? "text-rose-300" : "text-amber-300"}>{i.level} · {i.code}: {i.message}</li>)}</ul>
                : <p className="text-xs text-slate-400">No issues found.</p>}
            </div>)}
        </Card>
        <div className="space-y-4">
          <Card title="Results" subtitle="Recorded outputs from the 20-example evaluation (demo mode)"><AnalysisPicker /></Card>
          {!analysis ? <Loading /> : <><SourceBanner analysis={analysis} /><ReconstructionView analysis={analysis} /></>}
        </div>
      </div>
    </>
  );
}
