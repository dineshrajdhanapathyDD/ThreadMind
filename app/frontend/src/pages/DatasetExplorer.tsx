import { Upload } from "lucide-react";
import { useEffect, useState } from "react";
import { DistChart, toDist } from "../components/charts";
import { Badge, Button, Callout, Card, KV, Loading, PageHeader, Select, Stat } from "../components/ui";
import { api } from "../lib/api";
import { CATEGORY_LABELS, prettyLabel, shortHash } from "../lib/format";
import { useApp } from "../state";

export default function DatasetExplorer() {
  const { snapshot: s } = useApp();
  const [key, setKey] = useState("train_v1");
  const [category, setCategory] = useState("");
  const [domain, setDomain] = useState("");
  const [q, setQ] = useState("");
  const [offset, setOffset] = useState(0);
  const [page, setPage] = useState<{ total: number; rows: any[] } | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const [upload, setUpload] = useState<any>(null);
  const [uploading, setUploading] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  // Unknown until the snapshot has loaded: do not request rows before we know they are offered.
  const rowsAvailable = !!s && s.datasets.find((d) => d.key === key)?.rows_available !== false;
  useEffect(() => {
    setPage(null); setErr(null);
    if (!rowsAvailable) return;
    api.datasetRows(key, { offset, limit: 15, category, domain, q }).then(setPage).catch((e) => setErr(e.message));
  }, [key, offset, category, domain, q, rowsAvailable]);
  if (!s) return <Loading />;
  const ds = s.datasets.find((d) => d.key === key) ?? s.datasets[0];

  async function onFile(f: File) {
    setUploading(true); setUpload(null);
    try { setUpload({ name: f.name, ...(await api.validateDataset(await f.text())) }); }
    catch (e: any) { setUpload({ name: f.name, error: e.message }); }
    finally { setUploading(false); }
  }

  return (
    <>
      <PageHeader title="Dataset Explorer" description="Browse the ThreadMind datasets read-only. Files on disk are never modified." />
      <div className="mb-4"><Callout tone="warning" title="Synthetic data">{s.caveats.synthetic}</Callout></div>
      <div className="mb-4 flex flex-wrap gap-3">
        <Select label="Dataset" value={key} onChange={(v) => { setKey(v); setOffset(0); }} options={s.datasets.map((d) => ({ value: d.key, label: `${d.name} (${d.rows})` }))} />
        <Select label="Category" value={category} onChange={(v) => { setCategory(v); setOffset(0); }} options={[{ value: "", label: "All" }, ...Object.entries(CATEGORY_LABELS).map(([v, l]) => ({ value: v, label: l }))]} />
        <Select label="Domain" value={domain} onChange={(v) => { setDomain(v); setOffset(0); }} options={[{ value: "", label: "All" }, ...Object.keys(s.datasets[0].domain_distribution ?? {}).map((d) => ({ value: d, label: prettyLabel(d) }))]} />
        <label className="flex flex-col gap-1 text-xs text-slate-400">Search
          <input aria-label="Search dataset" value={q} onChange={(e) => { setQ(e.target.value); setOffset(0); }} placeholder="text or example ID"
            className="rounded-lg border border-slate-700 bg-slate-900 px-2 py-1.5 text-sm text-slate-100" /></label>
      </div>
      <div className="grid gap-4 lg:grid-cols-4">
        <Stat label="Rows" value={ds.rows ?? "—"} hint={ds.version} />
        <Stat label="SHA-256" value={<span className="font-mono text-sm">{shortHash(ds.sha256)}</span>} hint={ds.path} />
        <Stat label="Validation" value={ds.validation ? (ds.validation.rows_with_errors === 0 || ds.validation.rows_failing === 0 ? "0 errors" : String(ds.validation.rows_with_errors ?? ds.validation.rows_failing)) : "—"} hint={ds.validation && "human_reviewed" in ds.validation ? `human reviewed: ${ds.validation.human_reviewed}` : undefined} />
        <Stat label="Role" value={<span className="text-sm">{ds.role}</span>} />
      </div>
      {ds.category_distribution && (
        <div className="mt-4 grid gap-4 lg:grid-cols-2">
          <Card title="Categories"><DistChart data={toDist(ds.category_distribution, (k) => CATEGORY_LABELS[k] ?? k)} height={200} /></Card>
          <Card title="Domains"><DistChart data={toDist(ds.domain_distribution, prettyLabel)} height={200} color="#3b82f6" /></Card>
        </div>)}
      {ds.slices && (
        <Card title="Targeted evaluation slices" subtitle="Examples per slice in the frozen validation set; no model has been evaluated on it yet" className="mt-4">
          <DistChart data={toDist(ds.slices, prettyLabel)} height={260} color="#a855f7" />
        </Card>)}
      <Card title="Records" subtitle={page ? `${page.total} matching rows` : undefined} className="mt-4">
        {!rowsAvailable ? (
          <Callout tone="info" title="Rows not shown in the public demo">
            {ds.key === "val_v1"
              ? "The validation set is held out for future evaluation, so its rows are not published. Its size, hash and slice counts are shown above."
              : "Row browsing is limited to the 200-example benchmark in the public demo. Statistics, hashes and validation results for this dataset are shown above."}
          </Callout>
        ) : err ? <Callout tone="error">{err}</Callout> : !page ? <Loading /> : (
          <div className="space-y-2">
            {page.rows.map((r) => (
              <div key={r.example_id} className="rounded-lg border border-slate-800 bg-slate-950/40">
                <button onClick={() => setOpen(open === r.example_id ? null : r.example_id)} className="flex w-full flex-wrap items-center gap-2 p-3 text-left text-sm">
                  <span className="font-mono text-blue-300">{r.example_id}</span><Badge tone="planned">{CATEGORY_LABELS[r.category] ?? r.category}</Badge>
                  <Badge tone="planned">{prettyLabel(r.domain)}</Badge>{r.origin && <span className="text-[11px] text-slate-500">{r.origin}</span>}
                  <span className="ml-auto text-xs text-slate-500">{r.records?.length} records</span>
                </button>
                {open === r.example_id && (
                  <div className="grid gap-3 border-t border-slate-800 p-3 lg:grid-cols-2">
                    <div className="space-y-2">{r.records.map((x: any) => (
                      <div key={x.id} className="text-xs"><span className="font-mono text-blue-300">{x.id}</span> <span className="text-slate-500">{x.record_type} · {x.year}</span><p className="text-slate-300">{x.text}</p></div>))}</div>
                    <pre className="max-h-80 overflow-auto rounded bg-slate-950 p-2 text-[11px] text-slate-300">{JSON.stringify(JSON.parse(r.completion), null, 2)}</pre>
                  </div>)}
              </div>))}
            <div className="flex items-center justify-between pt-2">
              <Button variant="ghost" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - 15))}>Previous</Button>
              <span className="text-xs text-slate-500">{offset + 1}–{Math.min(offset + 15, page.total)} of {page.total}</span>
              <Button variant="ghost" disabled={offset + 15 >= page.total} onClick={() => setOffset(offset + 15)}>Next</Button>
            </div>
          </div>)}
      </Card>
      <Card title="Validate a new JSON / JSONL file" subtitle="Checked in memory with the project validator; nothing is saved." className="mt-4">
        <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-dashed border-slate-600 px-4 py-3 text-sm text-slate-300 hover:border-blue-500">
          <Upload size={16} />Choose file<input type="file" accept=".jsonl,.json" className="hidden" onChange={(e) => e.target.files?.[0] && onFile(e.target.files[0])} />
        </label>
        {uploading && <Loading label="Validating…" />}
        {upload && (upload.error ? <div className="mt-3"><Callout tone="error">{upload.error}</Callout></div> : (
          <div className="mt-3 space-y-2">
            <KV rows={[["File", upload.name], ["Rows", upload.rows], ["Parse errors", upload.parse_errors.length], ["Rows with errors", upload.rows_with_errors],
              ["Errors by code", Object.entries(upload.errors_by_code).map(([k, v]) => `${k}: ${v}`).join(", ") || "none"]]} />
            <p className="text-xs text-slate-500">{upload.note}</p>
          </div>))}
      </Card>
    </>
  );
}
