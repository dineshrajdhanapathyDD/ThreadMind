import { AlertTriangle, CheckCircle2, CircleDashed, Info, Loader2, Clock } from "lucide-react";
import type { ReactNode } from "react";

export function Card({ title, subtitle, actions, children, className = "" }:
  { title?: ReactNode; subtitle?: ReactNode; actions?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`rounded-xl border border-slate-800/80 bg-slate-900/60 p-5 shadow-lg shadow-black/20 backdrop-blur ${className}`}>
      {(title || actions) && (
        <header className="mb-4 flex flex-wrap items-start justify-between gap-2">
          <div>
            {title && <h2 className="text-sm font-semibold tracking-wide text-slate-100">{title}</h2>}
            {subtitle && <p className="mt-0.5 text-xs text-slate-400">{subtitle}</p>}
          </div>
          {actions}
        </header>
      )}
      {children}
    </section>
  );
}

export function Stat({ label, value, hint, icon }: { label: string; value: ReactNode; hint?: ReactNode; icon?: ReactNode }) {
  return (
    <div className="rounded-xl border border-slate-800/80 bg-gradient-to-br from-slate-900 to-slate-900/40 p-4">
      <div className="flex items-center gap-2 text-xs text-slate-400">{icon}{label}</div>
      <div className="mt-2 text-2xl font-semibold text-slate-50">{value}</div>
      {hint && <div className="mt-1 text-xs text-slate-500">{hint}</div>}
    </div>
  );
}

const STATUS_STYLES: Record<string, string> = {
  completed: "bg-emerald-500/10 text-emerald-300 ring-emerald-500/30",
  succeeded: "bg-emerald-500/10 text-emerald-300 ring-emerald-500/30",
  running: "bg-sky-500/10 text-sky-300 ring-sky-500/30",
  planned: "bg-slate-500/10 text-slate-300 ring-slate-500/30",
  pending: "bg-amber-500/10 text-amber-300 ring-amber-500/30",
  supported: "bg-emerald-500/10 text-emerald-300 ring-emerald-500/30",
  disputed: "bg-rose-500/10 text-rose-300 ring-rose-500/30",
  uncertain: "bg-amber-500/10 text-amber-300 ring-amber-500/30",
  insufficient: "bg-slate-500/15 text-slate-300 ring-slate-500/30",
  warning: "bg-amber-500/10 text-amber-300 ring-amber-500/30",
  error: "bg-rose-500/10 text-rose-300 ring-rose-500/30",
  demo: "bg-violet-500/10 text-violet-300 ring-violet-500/30",
};

export function Badge({ tone, children }: { tone: string; children: ReactNode }) {
  return <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-medium ring-1 ${STATUS_STYLES[tone] ?? STATUS_STYLES.planned}`}>{children}</span>;
}

export function StatusPill({ status }: { status: string }) {
  const icon = status === "completed" || status === "succeeded" ? <CheckCircle2 size={12} />
    : status === "running" ? <Loader2 size={12} className="animate-spin" /> : status === "planned" ? <CircleDashed size={12} /> : <Clock size={12} />;
  return <Badge tone={status}>{icon}{status}</Badge>;
}

export function Callout({ tone = "info", title, children }: { tone?: "info" | "warning" | "demo" | "error"; title?: string; children: ReactNode }) {
  const styles = {
    info: "border-sky-500/30 bg-sky-500/5 text-sky-100",
    warning: "border-amber-500/40 bg-amber-500/5 text-amber-100",
    demo: "border-violet-500/40 bg-violet-500/5 text-violet-100",
    error: "border-rose-500/40 bg-rose-500/5 text-rose-100",
  }[tone];
  const Icon = tone === "warning" || tone === "error" ? AlertTriangle : Info;
  return (
    <div role={tone === "error" ? "alert" : "note"} className={`flex gap-3 rounded-lg border px-4 py-3 text-sm ${styles}`}>
      <Icon size={18} className="mt-0.5 shrink-0" />
      <div>{title && <div className="font-semibold">{title}</div>}<div className="text-[13px] leading-relaxed opacity-90">{children}</div></div>
    </div>
  );
}

export function PageHeader({ title, description, actions }: { title: string; description?: string; actions?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-white">{title}</h1>
        {description && <p className="mt-1 max-w-3xl text-sm text-slate-400">{description}</p>}
      </div>
      {actions}
    </div>
  );
}

export function Loading({ label = "Loading…" }: { label?: string }) {
  return <div className="flex items-center gap-2 p-6 text-sm text-slate-400"><Loader2 size={16} className="animate-spin" />{label}</div>;
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="rounded-lg border border-dashed border-slate-700 p-6 text-center text-sm text-slate-400">{children}</div>;
}

export function Button({ children, variant = "primary", ...p }: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "ghost" }) {
  const cls = variant === "primary"
    ? "bg-gradient-to-r from-blue-600 to-violet-600 text-white hover:from-blue-500 hover:to-violet-500 disabled:opacity-40"
    : "border border-slate-700 bg-slate-800/60 text-slate-200 hover:bg-slate-800 disabled:opacity-40";
  return <button {...p} className={`inline-flex items-center gap-2 rounded-lg px-3 py-1.5 text-sm font-medium transition ${cls} ${p.className ?? ""}`}>{children}</button>;
}

export function KV({ rows }: { rows: [string, ReactNode][] }) {
  return (
    <dl className="grid grid-cols-1 gap-x-6 gap-y-2 text-sm sm:grid-cols-[minmax(140px,auto)_1fr]">
      {rows.map(([k, v]) => (
        <div key={k} className="contents"><dt className="text-slate-400">{k}</dt><dd className="break-words text-slate-100">{v}</dd></div>
      ))}
    </dl>
  );
}

export function Select({ value, onChange, options, label }: { value: string; onChange: (v: string) => void; options: { value: string; label: string }[]; label: string }) {
  return (
    <label className="flex flex-col gap-1 text-xs text-slate-400">{label}
      <select aria-label={label} value={value} onChange={(e) => onChange(e.target.value)}
        className="rounded-lg border border-slate-700 bg-slate-900 px-2 py-1.5 text-sm text-slate-100 focus:border-blue-500 focus:outline-none">
        {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
      </select>
    </label>
  );
}
