import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { DistChart, toDist } from "../components/charts";
import { Badge, Callout, Card, KV, Loading, PageHeader, Stat, StatusPill } from "../components/ui";
import { CATEGORY_LABELS, date, prettyLabel } from "../lib/format";
import { useApp } from "../state";

export default function AdaptionLab() {
  const { snapshot: s } = useApp();
  if (!s) return <Loading />;
  const a = s.adaption, ad = a.adaptive_data, as = a.autoscientist, cl = a.credit_ledger, m = s.model;
  const train = s.datasets[0];
  const hp = as.best_hyperparams ?? {};
  return (
    <>
      <PageHeader title="Adaption Lab" description="The Adaption workflow behind ThreadMind: Invent, Adaptive Data with Blueprint, Expand, raw upload and AutoScientist training. Values are recorded from the Adaption API and project logs; the app does not call Adaption live." />
      <h2 className="mb-3 text-sm font-semibold uppercase tracking-wider text-slate-400">A. Adaptive Data</h2>
      <div className="grid gap-4 lg:grid-cols-3">
        <Card title="Dataset generation history" className="lg:col-span-2">
          <div className="overflow-x-auto"><table className="w-full text-sm">
            <thead><tr className="text-left text-xs text-slate-400"><th className="pb-2 pr-3">Operation</th><th className="pb-2 pr-3">Rows</th><th className="pb-2 pr-3">Credits</th><th className="pb-2">Outcome</th></tr></thead>
            <tbody>{a.datasets_on_adaption.map((d: any) => (
              <tr key={d.key} className="border-t border-slate-800 align-top"><td className="py-2 pr-3 text-slate-200">{d.operation}<div className="font-mono text-[10px] text-slate-500">{d.id}</div></td>
                <td className="py-2 pr-3">{d.rows}</td><td className="py-2 pr-3">{d.credits}</td><td className="py-2 text-xs text-slate-300">{d.outcome}</td></tr>))}</tbody>
          </table></div>
        </Card>
        <div className="grid gap-3">
          <Stat label="Original vs expanded" value={`${ad.original_rows} → ${ad.expanded_rows}`} hint="seed rows → after Adaptive Data + Expand" />
          <Stat label="Rows passing ThreadMind checks" value={`${ad.adapted_seed_pass}/100 · ${ad.expand_pass}/900`} hint={`adapted seed · Expand; ${ad.adapted_semantic_pass} adapted rows passed semantic review`} />
          <Stat label="Adaption quality grade" value={`${ad.quality_grade_before} → ${ad.quality_grade_after}`} hint={`score ${ad.quality_score_before} → ${ad.quality_score_after}`} />
        </div>
      </div>
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card title="Training dataset v1 · categories" subtitle={`${train.rows} rows; Adaption-generated rows excluded after validation`}>
          <DistChart data={toDist(train.category_distribution, (k) => CATEGORY_LABELS[k] ?? k)} height={200} />
        </Card>
        <Card title="Training dataset v1 · domains"><DistChart data={toDist(train.domain_distribution, prettyLabel)} height={200} color="#3b82f6" /></Card>
      </div>
      <div className="mt-3"><Callout tone="info">{ad.note} Blueprint: <code>{ad.blueprint_file}</code>.</Callout></div>

      <h2 className="mb-3 mt-8 text-sm font-semibold uppercase tracking-wider text-slate-400">B. AutoScientist</h2>
      <div className="grid gap-4 lg:grid-cols-3">
        <Card title="Training run" actions={<StatusPill status={as.status} />}>
          <KV rows={[["Run ID", <code className="text-xs">{as.run_id}</code>], ["Model", as.model], ["Revision (eval)", <code className="text-xs">{m.base_revision.slice(0, 12)}</code>],
            ["Method", as.training_method], ["Iterations", `${as.iterations_completed} / ${as.max_iterations}`],
            ["Best win rate", `${as.best_win_rate} (target ${as.target_win_rate})`], ["Created", date(as.created_at?.replace(" ", "T"))], ["Completed", date(as.completed_at?.replace(" ", "T"))]]} />
          <p className="mt-3 text-[11px] text-slate-500">{as.win_rate_note}</p>
          <p className="mt-1 text-[11px] text-slate-500">{as.voucher_note}</p>
        </Card>
        <Card title="Best LoRA configuration">
          <KV rows={[["LoRA r / alpha", `${hp.lora_r} / ${hp.lora_alpha}`], ["Dropout", hp.lora_dropout], ["Epochs", hp.n_epochs], ["Learning rate", hp.learning_rate],
            ["Scheduler", `${hp.lr_scheduler_type}, warmup ${hp.warmup_ratio}`], ["Weight decay", hp.weight_decay], ["Modules", <span className="text-xs">{hp.lora_trainable_modules}</span>]]} />
        </Card>
        <Card title="Adapter">
          <KV rows={[["Format", m.adapter.format], ["Weights", `${(m.adapter.weights_bytes / 1e6).toFixed(1)} MB, ${m.adapter.tensors} tensors`],
            ["SHA-256", <code className="text-[10px]">{m.adapter.weights_sha256}</code>], ["Declared base", <Badge tone="warning">{m.adapter.declared_base}</Badge>]]} />
        </Card>
      </div>

      <h2 className="mb-3 mt-8 text-sm font-semibold uppercase tracking-wider text-slate-400">C. Visualize</h2>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="AutoScientist iterations" subtitle="Best win rate after each recorded status change (platform metric)">
          <ResponsiveContainer width="100%" height={220}>
            <LineChart data={as.progress.map((p: any, i: number) => ({ name: `#${i + 1} ${p.status}`, win: p.best_win_rate, it: p.iterations }))}>
              <CartesianGrid stroke="#1e293b" /><XAxis dataKey="name" stroke="#64748b" fontSize={11} /><YAxis domain={[0.4, 0.8]} stroke="#64748b" fontSize={11} />
              <Tooltip contentStyle={{ background: "#0f172a", border: "1px solid #334155" }} /><Line dataKey="win" stroke="#a78bfa" strokeWidth={2} dot />
            </LineChart>
          </ResponsiveContainer>
        </Card>
        <Card title="Training loss" subtitle={`trainer_state.json from the downloaded checkpoint · ${m.training.steps} steps, ${m.training.epochs} epochs`}>
          <ResponsiveContainer width="100%" height={220}>
            <LineChart data={m.training.loss_curve}>
              <CartesianGrid stroke="#1e293b" /><XAxis dataKey="step" stroke="#64748b" fontSize={11} /><YAxis stroke="#64748b" fontSize={11} />
              <Tooltip contentStyle={{ background: "#0f172a", border: "1px solid #334155" }} /><Line dataKey="loss" stroke="#60a5fa" dot={false} strokeWidth={2} />
            </LineChart>
          </ResponsiveContainer>
          <p className="text-[11px] text-slate-500">Eval loss: {m.training.eval_curve.map((e: any) => e.eval_loss.toFixed(4)).join(" → ")}</p>
        </Card>
      </div>
      <p className="mt-2 text-xs text-slate-500">Adaption's own Visualize feature runs in the Adaption web app; these charts are built locally from recorded artifacts.</p>

      <h2 className="mb-3 mt-8 text-sm font-semibold uppercase tracking-wider text-slate-400">D. Credit ledger</h2>
      <div className="grid gap-4 lg:grid-cols-3">
        <div className="grid gap-3">
          <Stat label="Starting balance" value={cl.starting_balance} hint="credits, 2026-12-07" />
          <Stat label="Consumed (recorded)" value={cl.consumed} hint="Invent 10 + Adaptive Data/Expand 10" />
          <Stat label="Last verified balance" value={cl.last_verified_balance} hint={`read ${date(cl.last_verified_at)} · not live`} />
        </div>
        <Card title="Operations" className="lg:col-span-2">
          <table className="w-full text-sm"><thead><tr className="text-left text-xs text-slate-400"><th className="pb-2">Operation</th><th className="pb-2">Quoted</th><th className="pb-2">Actual</th></tr></thead>
            <tbody>{cl.operations.map((o: any) => (
              <tr key={o.operation} className="border-t border-slate-800 align-top"><td className="py-2 text-slate-200">{o.operation}{o.note && <div className="text-[11px] text-amber-300">{o.note}</div>}</td><td>{o.quoted ?? "—"}</td><td>{o.actual}</td></tr>))}</tbody></table>
          <p className="mt-3 text-[11px] text-slate-500">{cl.note}</p>
        </Card>
      </div>
    </>
  );
}
