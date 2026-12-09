import { Badge, Callout, Card, KV, Loading, PageHeader, StatusPill } from "../components/ui";
import { shortHash } from "../lib/format";
import { useApp } from "../state";

export default function ModelStudio() {
  const { snapshot: s, health } = useApp();
  if (!s) return <Loading />;
  const m = s.model, a = m.adapter, c = m.compatibility, hp = m.training.best_hyperparams ?? {};
  return (
    <>
      <PageHeader title="Model Studio" description="Base model, LoRA adapter, training configuration and compatibility." />
      <div className="mb-4">
        <Callout tone="warning" title="Unresolved base-model identity">
          <div className="mb-1">Adapter metadata: <code>{c.declared_base}</code> · Inference model: <code>{c.inference_model}</code></div>
          {c.message}
        </Callout>
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Base model"><KV rows={[["Model", m.base_model], ["Revision", <code className="text-xs">{m.base_revision}</code>], ["Licence", m.licence],
          ["Load class", "AutoModelForImageTextToText (fp16 on Kaggle T4)"]]} /></Card>
        <Card title="ThreadMind LoRA adapter"><KV rows={[["Name", a.name], ["Format", a.format], ["PEFT", `${a.peft_type} · ${a.task_type}`], ["r / alpha / dropout", `${a.r} / ${a.lora_alpha} / ${a.lora_dropout?.toFixed?.(2) ?? a.lora_dropout}`],
          ["Target modules", (a.target_modules ?? []).join(", ")], ["Weights SHA-256", <code className="text-[10px]">{a.weights_sha256}</code>], ["Archive SHA-256", shortHash(a.archive_sha256)],
          ["Kaggle", a.kaggle_dataset], ["LoRA modules injected", `${a.lora_modules_injected_at_load} (recorded at load)`]]} /></Card>
        <Card title="Training configuration"><KV rows={[["Method", m.training.method], ["Dataset", <code className="text-xs">{m.training.dataset_id}</code>], ["Steps / epochs", `${m.training.steps} / ${m.training.epochs}`],
          ["Learning rate", hp.learning_rate], ["Batch size", String(hp.batch_size)], ["Scheduler", `${hp.lr_scheduler_type} (min lr ratio ${hp.min_lr_ratio})`], ["Train on inputs", String(hp.train_on_inputs)]]} /></Card>
        <Card title="Compatibility checks">
          <ul className="space-y-2 text-sm">
            <li className="flex justify-between">Architecture and tensor shapes match public base <Badge tone={c.architecture_compatible ? "supported" : "error"}>{String(c.architecture_compatible)}</Badge></li>
            <li className="flex justify-between">Tokenizer vocabulary identical <Badge tone={c.tokenizer_vocab_identical ? "supported" : "error"}>{String(c.tokenizer_vocab_identical)}</Badge></li>
            <li className="flex justify-between">Tokenizer merges identical <Badge tone={c.tokenizer_merges_identical ? "supported" : "error"}>{String(c.tokenizer_merges_identical)}</Badge></li>
            <li className="flex justify-between">Base weights verified identical <Badge tone="warning">not verified</Badge></li>
          </ul>
        </Card>
      </div>
      <Card title="Available models" className="mt-4">
        <table className="w-full text-sm"><thead><tr className="text-left text-xs text-slate-400"><th className="pb-2">Model</th><th className="pb-2">Serving</th><th className="pb-2">Recorded outputs</th></tr></thead>
          <tbody>{m.available_models.map((x: any) => (
            <tr key={x.key} className="border-t border-slate-800"><td className="py-2">{x.label}</td><td><StatusPill status={health?.inference_backend === "configured" ? "running" : "planned"} /> <span className="text-xs text-slate-500">{x.serving}</span></td><td>{x.recorded_outputs ? "yes (Kaggle runs)" : "no"}</td></tr>))}</tbody></table>
      </Card>
    </>
  );
}
