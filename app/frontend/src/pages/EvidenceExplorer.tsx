import { AlertTriangle } from "lucide-react";
import { useState } from "react";
import { AnalysisPicker } from "../components/AnalysisPicker";
import { SourceBanner } from "../components/Reconstruction";
import { Badge, Card, Empty, Loading, PageHeader } from "../components/ui";
import { invalidSourceIds } from "../lib/parse";
import { useApp } from "../state";
import { EVIDENCE } from "../types";

export default function EvidenceExplorer() {
  const { analysis, demoCache } = useApp();
  const [filter, setFilter] = useState<Set<string>>(new Set(EVIDENCE));
  if (!analysis) return <Loading />;
  const r = analysis.reconstruction;
  const bad = new Set(invalidSourceIds(r, analysis.records));
  const ex = analysis.exampleId ? demoCache[analysis.exampleId] : undefined;
  const gold = ex?.outputs.gold;
  const goldStatus = new Map((gold?.main_claims ?? []).map((c) => [[...c.source_ids].sort().join("|"), c.evidence_status]));
  const claims = (r?.main_claims ?? []).filter((c) => filter.has(c.evidence_status));
  const toggle = (s: string) => setFilter((f) => { const n = new Set(f); n.has(s) ? n.delete(s) : n.add(s); return n; });
  return (
    <>
      <PageHeader title="Evidence Explorer" description="Each extracted claim with its source records, evidence status and related relationships." />
      <Card className="mb-4"><AnalysisPicker /></Card>
      <div className="mb-4"><SourceBanner analysis={analysis} /></div>
      <div className="mb-4 flex flex-wrap gap-2" role="group" aria-label="Evidence status filters">
        {EVIDENCE.map((s) => <button key={s} aria-pressed={filter.has(s)} onClick={() => toggle(s)} className={filter.has(s) ? "" : "opacity-40"}><Badge tone={s}>{s}</Badge></button>)}
        <span className="ml-2 text-xs text-slate-500">confidence: {r?.overall_confidence ?? "—"}</span>
      </div>
      {!r ? <Empty>No parsed reconstruction for this output.</Empty> : (
        <div className="space-y-3">
          {claims.map((c, i) => {
            const invalid = c.source_ids.filter((s) => bad.has(s));
            const key = [...c.source_ids].sort().join("|");
            const expected = analysis.source !== "gold" ? goldStatus.get(key) : undefined;
            const rels = r.relationships.filter((x) => c.source_ids.includes(x.source_id) || c.source_ids.includes(x.target_id));
            return (
              <Card key={i} className={invalid.length ? "border-rose-500/50" : ""}>
                <div className="flex flex-wrap items-start gap-2">
                  <Badge tone={c.evidence_status}>{c.evidence_status}</Badge>
                  <p className="flex-1 text-sm text-slate-100">{c.claim}</p>
                </div>
                <div className="mt-2 flex flex-wrap gap-1 text-xs">Sources: {c.source_ids.map((s) => <code key={s} className={`rounded px-1 ${bad.has(s) ? "bg-rose-500/20 text-rose-300" : "bg-slate-800 text-blue-300"}`}>{s}</code>)}</div>
                {invalid.length > 0 && <p className="mt-2 flex items-center gap-1 text-xs text-rose-300"><AlertTriangle size={13} />Unsupported: cites records that were not supplied ({invalid.join(", ")}).</p>}
                {expected !== undefined && expected !== c.evidence_status && <p className="mt-2 flex items-center gap-1 text-xs text-amber-300"><AlertTriangle size={13} />Benchmark reference marks this claim “{expected}”.</p>}
                {expected === undefined && analysis.source !== "gold" && gold && <p className="mt-2 text-xs text-slate-500">No reference claim cites exactly these records.</p>}
                {rels.length > 0 && <ul className="mt-3 space-y-1 border-t border-slate-800 pt-2 text-xs text-slate-400">{rels.map((x, k) => <li key={k}><span className="font-mono">{x.source_id}</span> {x.relationship} <span className="font-mono">{x.target_id}</span>: {x.explanation}</li>)}</ul>}
              </Card>);
          })}
          {!claims.length && <Empty>No claims match the selected statuses.</Empty>}
        </div>)}
    </>
  );
}
