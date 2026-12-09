import type { Reconstruction, ResearchRecord, Snapshot, Stage } from "../types";

export const records: ResearchRecord[] = [
  { id: "P001", text: "Original study reports a gain.", year: 2015 },
  { id: "P002", text: "Replication finds no gain.", year: 2018 },
  { id: "P003", text: "Commentary on P002.", year: 2019 },
];

export const recon: Reconstruction = {
  research_question: "Does it work?",
  main_claims: [
    { claim: "Gain in setting A (13.9% vs 0.0%)", source_ids: ["P001"], evidence_status: "supported" },
    { claim: "No gain on repetition", source_ids: ["P002"], evidence_status: "uncertain" },
    { claim: "Disputed overall", source_ids: ["P001", "P002"], evidence_status: "disputed" },
    { claim: "Phantom claim", source_ids: ["P099"], evidence_status: "supported" },
  ],
  relationships: [
    { source_id: "P002", target_id: "P001", relationship: "contradicts", explanation: "P002 does not reproduce P001." },
    { source_id: "P003", target_id: "P002", relationship: "critiques", explanation: "P003 raises a concern about P002." },
    { source_id: "P004", target_id: "P001", relationship: "supports", explanation: "references a missing record" },
  ],
  limitations: [], contradictions: [{ description: "P001 vs P002", source_ids: ["P001", "P002"] }],
  research_progression: [{ step: 1, source_id: "P001", description: "start" }], unresolved_questions: [], overall_confidence: "low",
};

const m = (v: number) => ({ json_parse: 1, json_strict: v, schema: v, rel_macro_f1: v, rel_precision: v, rel_recall: v, claim_f1: v,
  attr_precision: v, attr_recall: v, contra_f1: v, unsupported: 0.01, invalid_ids: 0, confidence: v });

export const pairedStage: Stage = {
  stage: "short", paired: true,
  baseline: { available: true, examples: 20, metrics: m(0.5), by_category: {}, runtime: null },
  threadmind: { available: true, examples: 20, metrics: m(0.9), by_category: {}, runtime: null },
};
export const fullStage: Stage = {
  stage: "full", paired: false,
  baseline: { available: true, examples: 200, metrics: m(0.4), by_category: {}, runtime: null },
  threadmind: { available: false },
};

export const snapshot = {
  product: { name: "ThreadMind", title: "ThreadMind — Research Intelligence Platform", tagline: "t" },
  evaluation: { stages: { smoke: pairedStage, short: pairedStage, full: fullStage }, stage_labels: { smoke: "5", short: "20", full: "200" },
                runs: [], kaggle_quota: null, short_error_counts: null, failure_examples: [], caveats: ["identity caveat"] },
} as unknown as Snapshot;
