import { ArrowDownRight, ArrowUpRight, Minus } from "lucide-react";
import { delta, digitsFor, METRICS, num, round } from "../lib/format";
import type { Stage } from "../types";

/** Improvement indicator with a text label (not colour alone). better=null means no change or no data. */
export function DeltaBadge({ value, better, digits = 3 }: { value: number | null; better: boolean | null; digits?: number }) {
  if (value === null) return <span className="text-slate-500">—</span>;
  const Icon = value === 0 ? Minus : value > 0 ? ArrowUpRight : ArrowDownRight;
  const tone = better === true ? "text-emerald-300" : better === false ? "text-rose-300" : "text-slate-400";
  const word = better === true ? "improved" : better === false ? "worse" : "no change";
  return (
    <span className={`inline-flex items-center gap-1 font-mono ${tone}`}>
      <Icon size={13} aria-hidden />{`${value > 0 ? "+" : ""}${round(value, digits).toFixed(digits)}`}
      <span className="sr-only"> ({word})</span>
    </span>
  );
}

/** Baseline vs ThreadMind table. Shows "not available" instead of a number when a run has no results. */
export function MetricTable({ stage }: { stage: Stage }) {
  const b = stage.baseline, t = stage.threadmind;
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm" aria-label="Metric comparison">
        <thead>
          <tr className="border-b border-slate-800 text-left text-xs uppercase tracking-wide text-slate-400">
            <th className="py-2 pr-4">Metric</th><th className="py-2 pr-4">Baseline</th><th className="py-2 pr-4">ThreadMind</th><th className="py-2">Difference</th>
          </tr>
        </thead>
        <tbody>
          {METRICS.map((m) => {
            const bv = b.available ? b.metrics?.[m.key] : null;
            const tv = t.available ? t.metrics?.[m.key] : null;
            const d = delta(bv, tv, m.higher);
            return (
              <tr key={m.key} className="border-b border-slate-800/60">
                <td className="py-2 pr-4 text-slate-300">{m.label}{!m.higher && <span className="ml-1 text-[10px] text-slate-500">(lower is better)</span>}</td>
                <td className="py-2 pr-4 font-mono text-slate-200">{b.available ? num(bv, digitsFor(m.key)) : <span className="text-slate-500">not available</span>}</td>
                <td className="py-2 pr-4 font-mono text-slate-200">{t.available ? num(tv, digitsFor(m.key)) : <span className="text-slate-500">not available</span>}</td>
                <td className="py-2"><DeltaBadge value={d.value} better={d.better} digits={digitsFor(m.key)} /></td>
              </tr>);
          })}
        </tbody>
      </table>
    </div>
  );
}
