import { Download, FileJson, FileText } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Badge, Button, Callout, Card, Loading, PageHeader, StatusPill } from "../components/ui";
import { api, apiUrl } from "../lib/api";
import { download, num, reconstructionToMarkdown, shortHash } from "../lib/format";
import { useApp } from "../state";

type Doc = Awaited<ReturnType<typeof api.reports>>[number];

function DocLink({ doc, label }: { doc?: Doc; label?: string }) {
  if (!doc) return <Badge tone="planned">not available</Badge>;
  return doc.available
    ? <a href={apiUrl(`/api/reports/${doc.key}`)} download={doc.filename} className="inline-flex items-center gap-1 rounded-lg border border-slate-700 px-3 py-1 text-xs text-slate-200 hover:bg-slate-800"><Download size={12} />{label ?? "Download"}</a>
    : <Badge tone="planned">not available</Badge>;
}

export default function Reports() {
  const { snapshot: s, analysis } = useApp();
  const [docs, setDocs] = useState<Doc[] | null>(null);
  useEffect(() => { api.reports().then(setDocs).catch(() => setDocs([])); }, []);
  if (!s) return <Loading />;
  const ev = s.evaluation, full = ev.stages.full;
  const doc = (k: string) => docs?.find((d) => d.key === k);
  const exportJson = () => analysis && download(`threadmind_${analysis.exampleId ?? "import"}_${analysis.source}.json`,
    JSON.stringify({ provenance: { source: analysis.source, label: analysis.label, generated_live: false, synthetic: true }, records: analysis.records, reconstruction: analysis.reconstruction }, null, 2));
  const exportMd = () => analysis && download(`threadmind_${analysis.exampleId ?? "import"}_${analysis.source}.md`,
    `${reconstructionToMarkdown(analysis.reconstruction, `ThreadMind reconstruction — ${analysis.label}`)}\n> Provenance: ${analysis.label}. Not a live inference. ${s.caveats.synthetic}\n`, "text/markdown");
  const summaryKeys: [string, string, number?][] = [["Schema validity", "schema"], ["Relationship macro-F1", "rel_macro_f1"], ["Claim extraction F1", "claim_f1"],
    ["Evidence status accuracy", "status_acc"], ["Unsupported claim rate (lower is better)", "unsupported", 4]];
  return (
    <>
      <PageHeader title="Reports & Releases" description="Download reports and cards built from verified project artifacts, and export the current reconstruction." />
      <Card title="200-example evaluation report" subtitle="reports/THREADMIND_200_EXAMPLE_EVALUATION_REPORT.md · synthetic benchmark" actions={<DocLink doc={doc("evaluation-200")} label="Download report" />}>
        <div className="grid gap-4 lg:grid-cols-2">
          <section aria-label="Evaluation summary">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400">Evaluation summary</h3>
            {full.paired ? <table className="mt-2 w-full text-sm"><thead><tr className="text-left text-xs text-slate-500"><th className="pb-1">Metric</th><th className="pb-1">Baseline</th><th className="pb-1">ThreadMind</th></tr></thead>
              <tbody>{summaryKeys.map(([l, k, d]) => (
                <tr key={k} className="border-t border-slate-800"><td className="py-1.5 text-slate-300">{l}</td><td className="font-mono text-slate-400">{num(full.baseline.metrics?.[k], d)}</td><td className="font-mono text-violet-200">{num(full.threadmind.metrics?.[k], d)}</td></tr>))}
              </tbody></table> : <p className="mt-2 text-sm text-slate-400">ThreadMind 200-example results not available.</p>}
            <p className="mt-2 text-xs text-slate-400">200 examples per model, same IDs. <Link to="/evaluation" className="text-blue-300 hover:underline">Full metric comparison in the Evaluation Center →</Link></p>
          </section>
          <section aria-label="Report sections" className="space-y-3 text-sm">
            <div><h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400">Error analysis</h3>
              <p className="mt-1 text-slate-300">{ev.remaining_errors ? ev.remaining_errors.groups.map((g) => `${g.title} (${g.count})`).join("; ") : "Not available."}</p>
              <div className="mt-1"><DocLink doc={doc("remaining-errors")} label="Remaining-error analysis" /></div></div>
            <div><h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400">Benchmark limitations</h3>
              <ul className="mt-1 list-disc pl-5 text-slate-300">{(ev.limitations ?? []).map((l) => <li key={l}>{l}</li>)}</ul></div>
            <div><h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400">Reproducibility</h3>
              <p className="mt-1 text-slate-300">Outputs sha256: baseline <span className="font-mono text-xs">{shortHash(full.baseline.outputs_sha256)}</span>, ThreadMind <span className="font-mono text-xs">{shortHash(full.threadmind.outputs_sha256)}</span>. run_inference.py <span className="font-mono text-xs">{shortHash(full.baseline.run_inference_sha256)}</span>.</p>
              <div className="mt-1"><DocLink doc={doc("reproducibility")} label="Reproducibility guide" /></div></div>
          </section>
        </div>
        <div className="mt-4 space-y-2">
          <Callout tone="warning" title="Base-model identity caveat (open)">{s.caveats.identity}</Callout>
          <Callout tone="info" title="Template overlap caveat">{s.caveats.template}</Callout>
        </div>
      </Card>
      <div className="mt-4 grid gap-4 lg:grid-cols-3">
        <Card title="Current reconstruction" subtitle={analysis?.label}>
          <div className="flex flex-wrap gap-2">
            <Button onClick={exportJson} disabled={!analysis}><FileJson size={14} />JSON</Button>
            <Button variant="ghost" onClick={exportMd} disabled={!analysis}><FileText size={14} />Markdown</Button>
          </div>
          <p className="mt-3 text-[11px] text-slate-500">Exports include provenance and mark outputs as recorded, not live.</p>
        </Card>
        <Card title="Documents" className="lg:col-span-2">
          {!docs ? <Loading /> : (
            <ul className="divide-y divide-slate-800">{docs.map((d) => (
              <li key={d.key} className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-sm">
                <div><div className="text-slate-100">{d.title}</div><div className="text-[11px] text-slate-500">{d.filename} · {d.kind}</div></div>
                <DocLink doc={d} />
              </li>))}</ul>)}
        </Card>
      </div>
      <Card title="Release status" subtitle="Nothing has been uploaded or published" className="mt-4">
        <table className="w-full text-sm"><tbody>
          {([["Private Kaggle evaluation datasets", "completed", ""], ["Release checklist and draft cards", "completed", "docs/THREADMIND_RELEASE_CHECKLIST.md"],
             ["Hugging Face model (threadmind-research, adapter; merged weights optional)", "pending", "requires your approval"], ["Kaggle model", "pending", "requires your approval"],
             ["GitHub repository", "planned", ""], ["Enhanced adapter (cycle 2)", "planned", "only after independent validation"]] as const).map(([k, v, note]) => (
            <tr key={k} className="border-t border-slate-800 first:border-0"><td className="py-2 text-slate-300">{k}{note && <span className="block text-[11px] text-slate-500">{note}</span>}</td><td><StatusPill status={v} /></td></tr>))}
        </tbody></table>
        <div className="mt-3 space-y-2">
          <Callout tone="warning" title="Before release">Open items: the base-model identity answer from Adaption, the training-data licence choice and your approval. The adapter metadata is not edited silently. <DocLink doc={doc("release-checklist")} label="Release checklist" /></Callout>
          <Callout tone="info" title="Dataset provenance">Training data: 100 seed rows + 920 generator-v2 rows, all generated locally; Adaption Invent, Expand and adapted rows were excluded after validation. {s.caveats.synthetic}</Callout>
        </div>
      </Card>
    </>
  );
}
