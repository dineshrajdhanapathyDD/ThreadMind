import { Boxes, Database, FlaskConical, Layers, Network, TestTube2 } from "lucide-react";
import { Link } from "react-router-dom";
import { Callout, Card, Loading, PageHeader, Stat, StatusPill } from "../components/ui";
import { date, num } from "../lib/format";
import { useApp } from "../state";

export default function Overview() {
  const { snapshot: s } = useApp();
  if (!s) return <Loading />;
  const o = s.overview, ev = s.evaluation, as = s.adaption.autoscientist;
  const short = ev.stages.short, full = ev.stages.full;
  const activity = [
    ...ev.runs.filter((r) => r.completed_at).map((r) => ({ at: r.completed_at!, text: `${r.label} completed on Kaggle` })),
    ...(as.completed_at ? [{ at: as.completed_at.replace(" ", "T"), text: `AutoScientist run ${as.run_id.slice(0, 8)} succeeded (best win rate ${as.best_win_rate})` }] : []),
    ...s.adaption.credit_ledger.entries.slice(1).filter((e: any) => e.change).map((e: any) => ({ at: e.at, text: `Adaption credits ${e.change}: ${e.label}` })),
  ].sort((a, b) => b.at.localeCompare(a.at)).slice(0, 7);
  return (
    <>
      <PageHeader title={s.product.title} description={`${s.product.tagline} An AI research knowledge reconstruction platform that maps claims, evidence, relationships, contradictions and research progression across fragmented research records.`} />
      <div className="mb-6"><Callout tone="demo" title="Demo mode">{s.inference.message}</Callout></div>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
        <Stat label="Training examples" value={o.training_examples.toLocaleString()} icon={<Database size={14} />} hint="synthetic, train v1" />
        <Stat label="Benchmark examples" value={o.benchmark_examples} icon={<TestTube2 size={14} />} hint="held out" />
        <Stat label="Categories" value={o.categories} icon={<Layers size={14} />} />
        <Stat label="Domains" value={o.domains} icon={<Network size={14} />} />
        <Stat label="Base model" value={<span className="text-base">{o.base_model}</span>} icon={<Boxes size={14} />} />
        <Stat label="Trained adapter" value={<span className="text-base">{o.adapter}</span>} icon={<FlaskConical size={14} />} hint="LoRA r32" />
      </div>
      <div className="mt-6 grid gap-4 lg:grid-cols-3">
        <Card title="Project milestones" subtitle="Completed, planned and pending work">
          <ul className="space-y-2.5 text-sm" aria-label="Project milestones">
            {(s.milestones ?? s.timeline.map((t) => ({ label: t.step, status: t.status, note: undefined as string | undefined }))).map((m) => (
              <li key={m.label} className="flex items-start justify-between gap-2">
                <span className="text-slate-300">{m.label}{m.note && <span className="block text-[11px] text-slate-500">{m.note}</span>}</span>
                <StatusPill status={m.status} /></li>))}
          </ul>
        </Card>
        <Card title="Latest verified metrics" subtitle="Synthetic benchmark; sample sizes stated" className="lg:col-span-2">
          <div className="grid gap-4 md:grid-cols-2">
            <div className="rounded-lg bg-slate-950/50 p-4">
              <div className="text-xs text-slate-400">200-example paired evaluation (40 per category) · current</div>
              {full.paired ? (
                <div className="mt-3 space-y-2 text-sm">
                  {[["Schema validity", "schema"], ["Relationship macro-F1", "rel_macro_f1"], ["Claim extraction F1", "claim_f1"], ["Evidence attribution accuracy", "attr_recall"], ["Evidence status accuracy", "status_acc"], ["Contradiction F1 (example)", "contra_f1"]].map(([l, k]) => (
                    <div key={k} className="flex justify-between gap-2"><span className="text-slate-300">{l}</span>
                      <span className="font-mono"><span className="text-slate-400">{num(full.baseline.metrics?.[k])}</span> → <span className="text-violet-300">{num(full.threadmind.metrics?.[k])}</span></span></div>))}
                  <div className="flex justify-between gap-2"><span className="text-slate-300">Unsupported claim rate <span className="text-[10px] text-slate-500">(lower is better)</span></span>
                    <span className="font-mono"><span className="text-slate-400">{num(full.baseline.metrics?.unsupported, 4)}</span> → <span className="text-violet-300">{num(full.threadmind.metrics?.unsupported, 4)}</span></span></div>
                </div>) : <p className="mt-3 text-sm text-slate-400">ThreadMind 200-example results not available.</p>}
              <p className="mt-3 text-[11px] text-slate-500">Baseline → ThreadMind, same 200 example IDs. Not evidence of performance on real research documents.</p>
            </div>
            <div className="rounded-lg bg-slate-950/50 p-4">
              <div className="text-xs text-slate-400">20-example evaluation (4 per category) · historical</div>
              <div className="mt-3 space-y-2 text-sm">
                {[["Relationship macro-F1", "rel_macro_f1"], ["Claim extraction F1", "claim_f1"], ["Schema validity", "schema"]].map(([l, k]) => (
                  <div key={k} className="flex justify-between gap-2"><span className="text-slate-300">{l}</span>
                    <span className="font-mono"><span className="text-slate-400">{num(short.baseline.metrics?.[k])}</span> → <span className="text-violet-300">{num(short.threadmind.metrics?.[k])}</span></span></div>))}
              </div>
              <p className="mt-3 text-[11px] text-slate-500">Small sample; kept for the record and not combined with the 200-example results.</p>
              {ev.remaining_errors && <div className="mt-4 border-t border-slate-800 pt-3 text-xs text-slate-400">
                <div className="text-slate-300">Largest remaining error</div>
                {ev.remaining_errors.groups[0].title}: {ev.remaining_errors.groups[0].count}.
              </div>}
            </div>
          </div>
          <Link to="/evaluation" className="mt-4 inline-block text-xs text-blue-300 hover:underline">Open Evaluation Center →</Link>
        </Card>
      </div>
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card title="Experiment history">
          <table className="w-full text-sm">
            <thead><tr className="text-left text-xs text-slate-400"><th className="pb-2">Run</th><th className="pb-2">Status</th><th className="pb-2">Completed</th></tr></thead>
            <tbody>
              <tr className="border-t border-slate-800"><td className="py-2 text-slate-300">AutoScientist SFT ({as.run_id?.slice(0, 8)})</td><td><StatusPill status={as.status} /></td><td className="text-xs text-slate-400">{date(as.completed_at?.replace(" ", "T"))}</td></tr>
              {ev.runs.map((r) => (
                <tr key={r.key} className="border-t border-slate-800"><td className="py-2 text-slate-300">{r.label}</td><td><StatusPill status={r.status} /></td><td className="text-xs text-slate-400">{r.completed_at ? date(r.completed_at) : r.checked_at ? `checked ${date(r.checked_at)}` : "—"}</td></tr>))}
            </tbody>
          </table>
        </Card>
        <Card title="Recent activity">
          <ul className="space-y-3 text-sm">{activity.map((a, i) => (
            <li key={i} className="flex gap-3"><span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-violet-500" /><div><div className="text-slate-200">{a.text}</div><div className="text-xs text-slate-500">{date(a.at)}</div></div></li>))}</ul>
        </Card>
      </div>
      <div className="mt-4"><Callout tone="warning" title="Base-model identity (unresolved)">{s.caveats.identity}</Callout></div>
    </>
  );
}
