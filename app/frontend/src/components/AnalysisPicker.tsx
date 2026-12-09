import { useEffect, useState } from "react";
import { api } from "../lib/api";
import { CATEGORY_LABELS } from "../lib/format";
import { SOURCE_LABELS, useApp } from "../state";
import type { DemoExampleSummary } from "../types";
import { Select } from "./ui";

/** Choose a demo example (20-example stage) and which recorded output to view. */
export function AnalysisPicker() {
  const { analysis, loadDemo } = useApp();
  const [list, setList] = useState<DemoExampleSummary[]>([]);
  useEffect(() => { api.demoList().then(setList).catch(() => setList([])); }, []);
  const ex = analysis?.exampleId ?? "TM-BENCH-0081";
  const src = analysis?.source && analysis.source !== "imported" ? analysis.source : "threadmind";
  return (
    <div className="flex flex-wrap gap-3">
      <Select label="Example (20-example evaluation set)" value={ex} onChange={(v) => loadDemo(v, src)}
        options={list.map((e) => ({ value: e.example_id, label: `${e.example_id} · ${CATEGORY_LABELS[e.category] ?? e.category}` }))} />
      <Select label="Output" value={src} onChange={(v) => loadDemo(ex, v as any)}
        options={(["threadmind", "baseline", "gold"] as const).map((s) => ({ value: s, label: SOURCE_LABELS[s] }))} />
    </div>
  );
}
