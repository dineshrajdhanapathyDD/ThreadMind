import type { Edge, Node } from "@xyflow/react";
import type { Reconstruction, ResearchRecord } from "../types";

export const REL_COLORS: Record<string, string> = {
  supports: "#34d399", contradicts: "#f87171", extends: "#60a5fa", replicates: "#2dd4bf", critiques: "#fbbf24",
  uses_same_method: "#a78bfa", follow_up: "#818cf8", unrelated: "#64748b", insufficient_evidence: "#94a3b8",
};

export interface GraphOptions {
  hidden?: Set<string>;
  highlightContradictions?: boolean;
  search?: string;
}

export interface RecordNodeData extends Record<string, unknown> {
  record: ResearchRecord;
  matched: boolean;
  inContradiction: boolean;
}

/** Deterministic layout: columns by year (records without a year go last), rows within a column. */
export function layoutPositions(records: ResearchRecord[]): Record<string, { x: number; y: number }> {
  const years = [...new Set(records.map((r) => r.year ?? 9999))].sort((a, b) => a - b);
  const pos: Record<string, { x: number; y: number }> = {};
  years.forEach((y, col) => {
    records.filter((r) => (r.year ?? 9999) === y).forEach((r, row) => { pos[r.id] = { x: col * 300, y: row * 170 + (col % 2) * 60 }; });
  });
  return pos;
}

export function contradictionPairs(recon: Reconstruction | null): Set<string> {
  const s = new Set<string>();
  recon?.contradictions?.forEach((c) => {
    const ids = c.source_ids ?? [];
    for (let i = 0; i < ids.length; i++) for (let j = i + 1; j < ids.length; j++) s.add([ids[i], ids[j]].sort().join("|"));
  });
  recon?.relationships?.forEach((r) => { if (r.relationship === "contradicts") s.add([r.source_id, r.target_id].sort().join("|")); });
  return s;
}

export function buildGraph(records: ResearchRecord[], recon: Reconstruction | null, opts: GraphOptions = {}) {
  const pos = layoutPositions(records);
  const ids = new Set(records.map((r) => r.id));
  const pairs = contradictionPairs(recon);
  const inContra = new Set<string>();
  pairs.forEach((p) => p.split("|").forEach((x) => inContra.add(x)));
  const q = (opts.search ?? "").trim().toLowerCase();
  const nodes: Node<RecordNodeData>[] = records.map((r) => ({
    id: r.id, type: "record", position: pos[r.id],
    data: { record: r, matched: !!q && `${r.id} ${r.title ?? ""} ${r.text}`.toLowerCase().includes(q),
            inContradiction: !!opts.highlightContradictions && inContra.has(r.id) },
  }));
  const edges: Edge[] = (recon?.relationships ?? [])
    .filter((r) => ids.has(r.source_id) && ids.has(r.target_id) && !opts.hidden?.has(r.relationship))
    .map((r, i) => {
      const contra = pairs.has([r.source_id, r.target_id].sort().join("|"));
      const hl = !!opts.highlightContradictions && contra;
      const color = REL_COLORS[r.relationship] ?? "#94a3b8";
      return {
        id: `e${i}-${r.source_id}-${r.target_id}`, source: r.source_id, target: r.target_id, label: r.relationship,
        data: { relationship: r.relationship, explanation: r.explanation, contradiction: contra },
        animated: hl, markerEnd: { type: "arrowclosed" as any, color },
        style: { stroke: color, strokeWidth: hl ? 3 : 1.6, opacity: opts.highlightContradictions && !contra ? 0.25 : 1 },
        labelStyle: { fill: "#e2e8f0", fontSize: 11 }, labelBgStyle: { fill: "#0f172a" }, labelBgPadding: [4, 2] as [number, number],
      } as Edge;
    });
  const dropped = (recon?.relationships ?? []).filter((r) => !ids.has(r.source_id) || !ids.has(r.target_id)).length;
  return { nodes, edges, droppedEdges: dropped };
}
