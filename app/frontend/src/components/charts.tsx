import { num } from "../lib/format";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

const axis = { stroke: "#64748b", fontSize: 11 };
const tip = { contentStyle: { background: "#0f172a", border: "1px solid #334155", borderRadius: 8, fontSize: 12 } };

export function DistChart({ data, height = 240, color = "#6366f1" }: { data: { name: string; value: number }[]; height?: number; color?: string }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} layout="vertical" margin={{ left: 20, right: 16 }}>
        <CartesianGrid stroke="#1e293b" horizontal={false} />
        <XAxis type="number" {...axis} />
        <YAxis type="category" dataKey="name" width={150} {...axis} />
        <Tooltip {...tip} cursor={{ fill: "#1e293b" }} />
        <Bar dataKey="value" fill={color} radius={[0, 4, 4, 0]} />
      </BarChart>
    </ResponsiveContainer>
  );
}

export function CompareChart({ data, height = 300, labels = ["Baseline", "ThreadMind"] }:
  { data: { name: string; baseline: number | null; threadmind: number | null }[]; height?: number; labels?: [string, string] | string[] }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ left: 0, right: 8, bottom: 40 }}>
        <CartesianGrid stroke="#1e293b" vertical={false} />
        <XAxis dataKey="name" {...axis} angle={-25} textAnchor="end" interval={0} height={70} />
        <YAxis domain={[0, 1]} {...axis} />
        <Tooltip {...tip} cursor={{ fill: "#1e293b" }} formatter={(v: number) => (v == null ? "—" : num(v))} />
        <Legend wrapperStyle={{ fontSize: 12 }} />
        <Bar dataKey="baseline" name={labels[0]} fill="#64748b" radius={[4, 4, 0, 0]} />
        <Bar dataKey="threadmind" name={labels[1]} fill="#7c3aed" radius={[4, 4, 0, 0]} />
      </BarChart>
    </ResponsiveContainer>
  );
}

export const toDist = (o?: Record<string, number> | null, label: (s: string) => string = (s) => s) =>
  Object.entries(o ?? {}).sort((a, b) => b[1] - a[1]).map(([k, v]) => ({ name: label(k), value: v }));
