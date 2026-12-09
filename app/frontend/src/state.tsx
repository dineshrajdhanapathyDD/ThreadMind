import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api } from "./lib/api";
import type { Analysis, DemoExample, OutputSource, Snapshot } from "./types";

interface AppState {
  snapshot: Snapshot | null;
  snapshotError: string | null;
  health: { status: string; inference_backend: string; mode: string } | null;
  analysis: Analysis | null;
  setAnalysis: (a: Analysis) => void;
  loadDemo: (exampleId: string, source: Exclude<OutputSource, "imported">) => Promise<void>;
  demoCache: Record<string, DemoExample>;
}

const Ctx = createContext<AppState | null>(null);

export const SOURCE_LABELS: Record<OutputSource, string> = {
  gold: "Reference answer (benchmark gold)",
  baseline: "Baseline Qwen3.5-4B — recorded Kaggle output",
  threadmind: "ThreadMind LoRA — recorded Kaggle output",
  imported: "Imported by you (not model output)",
};

export function AppProvider({ children }: { children: ReactNode }) {
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [snapshotError, setSnapshotError] = useState<string | null>(null);
  const [health, setHealth] = useState<AppState["health"]>(null);
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [demoCache, setDemoCache] = useState<Record<string, DemoExample>>({});

  useEffect(() => {
    api.snapshot().then(setSnapshot).catch((e) => setSnapshotError(e.message));
    api.health().then(setHealth).catch(() => setHealth(null));
  }, []);

  const loadDemo = useCallback(async (exampleId: string, source: Exclude<OutputSource, "imported">) => {
    const ex = demoCache[exampleId] ?? (await api.demo(exampleId));
    setDemoCache((c) => ({ ...c, [exampleId]: ex }));
    setAnalysis({ records: ex.records, reconstruction: ex.outputs[source] ?? null, source,
                  label: `${exampleId} · ${SOURCE_LABELS[source]}`, exampleId });
  }, [demoCache]);

  useEffect(() => { if (!analysis) loadDemo("TM-BENCH-0081", "threadmind").catch(() => undefined); }, [analysis, loadDemo]);

  return <Ctx.Provider value={{ snapshot, snapshotError, health, analysis, setAnalysis, loadDemo, demoCache }}>{children}</Ctx.Provider>;
}

export function useApp() {
  const v = useContext(Ctx);
  if (!v) throw new Error("useApp outside AppProvider");
  return v;
}
