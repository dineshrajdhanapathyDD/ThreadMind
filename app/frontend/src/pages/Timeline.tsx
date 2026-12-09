import { Loading, PageHeader, StatusPill } from "../components/ui";
import { useApp } from "../state";

const DOT: Record<string, string> = { completed: "bg-emerald-400", running: "bg-sky-400 animate-pulse", planned: "bg-slate-600", pending: "bg-amber-400" };

export default function Timeline() {
  const { snapshot: s } = useApp();
  if (!s) return <Loading />;
  return (
    <>
      <PageHeader title="Project Timeline" description="Development steps with dates from project logs (UTC). Planned and pending work has no date; pending means it is waiting on a decision or approval." />
      <ol className="relative ml-3 border-l border-slate-800" aria-label="Project timeline">
        {s.timeline.map((t, i) => (
          <li key={t.step} className="mb-6 ml-6">
            <span className={`absolute -left-[7px] mt-1.5 h-3.5 w-3.5 rounded-full ring-4 ring-slate-950 ${DOT[t.status]}`} />
            <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs text-slate-500">{String(i + 1).padStart(2, "0")}</span>
                <h3 className="text-sm font-semibold text-slate-100">{t.step}</h3>
                <StatusPill status={t.status} />
                <span className="ml-auto text-xs text-slate-400">{t.date ?? "planned"}</span>
              </div>
              <p className="mt-1.5 text-sm text-slate-400">{t.detail}</p>
            </div>
          </li>))}
      </ol>
    </>
  );
}
