import {
  Background, Controls, Handle, MiniMap, Position, ReactFlow, ReactFlowProvider, useEdgesState, useNodesState,
  useReactFlow, type Edge, type NodeProps, type Node,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { RotateCcw, Search } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { buildGraph, REL_COLORS, type RecordNodeData } from "../lib/graph";
import { prettyLabel } from "../lib/format";
import { RELATIONSHIPS, type Analysis } from "../types";
import { Badge, Button, Card, KV } from "./ui";

function RecordNode({ data, selected }: NodeProps<Node<RecordNodeData>>) {
  const r = data.record;
  const ring = data.inContradiction ? "ring-2 ring-rose-500/70" : data.matched ? "ring-2 ring-amber-400" : selected ? "ring-2 ring-blue-500" : "ring-1 ring-slate-700";
  return (
    <div className={`w-56 rounded-xl bg-slate-900/95 p-3 text-left shadow-xl ${ring}`}>
      <Handle type="target" position={Position.Left} className="!bg-slate-500" />
      <div className="flex items-center justify-between gap-2">
        <span className="font-mono text-sm font-semibold text-blue-300">{r.id}</span>
        <span className="text-[10px] text-slate-500">{r.year ?? ""}</span>
      </div>
      <div className="mt-1 line-clamp-2 text-[11px] text-slate-300">{r.title || r.text}</div>
      {r.record_type && <div className="mt-2 text-[10px] uppercase tracking-wide text-slate-500">{prettyLabel(r.record_type)}</div>}
      <Handle type="source" position={Position.Right} className="!bg-slate-500" />
    </div>
  );
}

const nodeTypes = { record: RecordNode };

function GraphInner({ analysis }: { analysis: Analysis }) {
  const [search, setSearch] = useState("");
  const [hidden, setHidden] = useState<Set<string>>(new Set());
  const [highlight, setHighlight] = useState(false);
  const [selNode, setSelNode] = useState<string | null>(null);
  const [selEdge, setSelEdge] = useState<Edge | null>(null);
  const [layoutKey, setLayoutKey] = useState(0);
  const { fitView } = useReactFlow();

  const g = useMemo(() => buildGraph(analysis.records, analysis.reconstruction, { hidden, highlightContradictions: highlight, search }),
    [analysis, hidden, highlight, search]);
  const [nodes, setNodes, onNodesChange] = useNodesState<Node<RecordNodeData>>(g.nodes);
  const [edges, setEdges, onEdgesChange] = useEdgesState(g.edges);

  // keep user-dragged positions unless the layout is reset or the analysis changes
  useEffect(() => {
    setNodes((cur) => g.nodes.map((n) => ({ ...n, position: cur.find((c) => c.id === n.id)?.position ?? n.position })));
    setEdges(g.edges);
  }, [g, setNodes, setEdges]);
  useEffect(() => { setNodes(g.nodes); setSelNode(null); setSelEdge(null); setTimeout(() => fitView({ padding: 0.2 }), 50); },
    [analysis, layoutKey]); // eslint-disable-line react-hooks/exhaustive-deps

  const present = new Set((analysis.reconstruction?.relationships ?? []).map((r) => r.relationship));
  const rec = analysis.records.find((r) => r.id === selNode);
  const related = (analysis.reconstruction?.relationships ?? []).filter((r) => r.source_id === selNode || r.target_id === selNode);
  const toggle = (t: string) => setHidden((h) => { const n = new Set(h); n.has(t) ? n.delete(t) : n.add(t); return n; });

  return (
    <div className="grid gap-4 xl:grid-cols-[1fr_340px]">
      <div className="space-y-3">
        <div className="flex flex-wrap items-center gap-2">
          <label className="relative">
            <Search size={14} className="absolute left-2 top-2.5 text-slate-500" />
            <input aria-label="Search nodes" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search records…"
              className="w-56 rounded-lg border border-slate-700 bg-slate-900 py-1.5 pl-7 pr-2 text-sm text-slate-100 focus:border-blue-500 focus:outline-none" />
          </label>
          <Button variant={highlight ? "primary" : "ghost"} onClick={() => setHighlight((v) => !v)} aria-pressed={highlight}>Highlight contradictions</Button>
          <Button variant="ghost" onClick={() => setLayoutKey((k) => k + 1)}><RotateCcw size={14} />Reset layout</Button>
        </div>
        <div className="flex flex-wrap gap-1.5" role="group" aria-label="Relationship filters">
          {RELATIONSHIPS.map((t) => (
            <button key={t} onClick={() => toggle(t)} aria-pressed={!hidden.has(t)} disabled={!present.has(t)}
              className={`rounded-full px-2.5 py-1 text-[11px] ring-1 transition disabled:opacity-30 ${hidden.has(t) ? "text-slate-500 ring-slate-700" : "text-slate-100 ring-slate-600"}`}
              style={{ backgroundColor: hidden.has(t) ? "transparent" : `${REL_COLORS[t]}22` }}>
              <span className="mr-1 inline-block h-2 w-2 rounded-full" style={{ background: REL_COLORS[t] }} />{prettyLabel(t)}
            </button>))}
        </div>
        <div className="h-[560px] overflow-hidden rounded-xl border border-slate-800 bg-slate-950" data-testid="graph-canvas">
          <ReactFlow nodes={nodes} edges={edges} nodeTypes={nodeTypes} onNodesChange={onNodesChange} onEdgesChange={onEdgesChange}
            onNodeClick={(_, n) => { setSelNode(n.id); setSelEdge(null); }} onEdgeClick={(_, e) => { setSelEdge(e); setSelNode(null); }}
            fitView colorMode="dark" minZoom={0.2}>
            <Background gap={24} color="#1e293b" />
            <Controls />
            <MiniMap pannable zoomable maskColor="rgba(2,6,23,0.7)" nodeColor={() => "#334155"} />
          </ReactFlow>
        </div>
        {g.droppedEdges > 0 && <p className="text-xs text-rose-300">{g.droppedEdges} relationship(s) reference records that are not supplied and are not drawn.</p>}
      </div>
      <Card title={rec ? `Record ${rec.id}` : selEdge ? "Relationship" : "Details"} subtitle={rec || selEdge ? undefined : "Select a node or an edge."}>
        {rec && (
          <div className="space-y-3 text-sm">
            <KV rows={[["Type", rec.record_type ?? "—"], ["Year", rec.year ?? "—"], ["Design", rec.study_design ?? "—"], ["Synthetic", rec.synthetic ? "yes" : "unknown"]]} />
            {rec.title && <p className="font-medium text-slate-100">{rec.title}</p>}
            <p className="text-slate-300">{rec.text}</p>
            <div className="space-y-2">{related.map((r, i) => (
              <div key={i} className="rounded-lg bg-slate-950/60 p-2 text-xs text-slate-300">
                <span className="font-mono">{r.source_id}</span> <Badge tone="planned">{r.relationship}</Badge> <span className="font-mono">{r.target_id}</span>
                <div className="mt-1">{r.explanation}</div>
              </div>))}</div>
          </div>)}
        {selEdge && (
          <div className="space-y-2 text-sm">
            <div><span className="font-mono">{selEdge.source}</span> <Badge tone={(selEdge.data as any)?.contradiction ? "disputed" : "planned"}>{String((selEdge.data as any)?.relationship)}</Badge> <span className="font-mono">{selEdge.target}</span></div>
            <p className="text-slate-300">{String((selEdge.data as any)?.explanation ?? "")}</p>
          </div>)}
      </Card>
    </div>
  );
}

export function KnowledgeGraph({ analysis }: { analysis: Analysis }) {
  return <ReactFlowProvider><GraphInner analysis={analysis} /></ReactFlowProvider>;
}
