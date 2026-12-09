export const CATEGORY_LABELS: Record<string, string> = {
  relationship_linking: "Relationship linking",
  claim_evidence_extraction: "Claim & evidence",
  conflicting_findings: "Conflicting findings",
  limitations_follow_up: "Limitations & follow-up",
  missing_evidence_uncertainty: "Missing evidence",
};

export const METRICS: { key: string; label: string; higher: boolean }[] = [
  { key: "json_parse", label: "JSON parse success", higher: true },
  { key: "json_strict", label: "Strict JSON validity", higher: true },
  { key: "schema", label: "Schema validity", higher: true },
  { key: "rel_macro_f1", label: "Relationship macro-F1", higher: true },
  { key: "rel_precision", label: "Relationship precision", higher: true },
  { key: "rel_recall", label: "Relationship recall", higher: true },
  { key: "claim_f1", label: "Claim extraction F1", higher: true },
  { key: "attr_precision", label: "Evidence attribution precision", higher: true },
  { key: "attr_recall", label: "Evidence attribution accuracy (recall)", higher: true },
  { key: "status_acc", label: "Evidence status accuracy", higher: true },
  { key: "contra_f1", label: "Contradiction F1 (example)", higher: true },
  { key: "contra_pair_f1", label: "Contradiction F1 (pair)", higher: true },
  { key: "unsupported", label: "Unsupported claim rate", higher: false },
  { key: "invalid_ids", label: "Invalid source ID rate", higher: false },
  { key: "confidence", label: "Confidence accuracy", higher: true },
];

export const pct = (v: number | null | undefined, digits = 1) =>
  v === null || v === undefined ? "—" : `${(v * 100).toFixed(digits)}%`;
/** Round half away from zero on the decimal value (toFixed alone turns 0.9245 into 0.924 because of binary floats). */
export const round = (v: number, digits: number) => {
  const f = 10 ** digits;
  return (Math.sign(v) * Math.round(Math.abs(v) * f + 1e-6)) / f;
};
export const num = (v: number | null | undefined, digits = 3) =>
  v === null || v === undefined ? "—" : round(v, digits).toFixed(digits);
/** Rate metrics are small; show 4 decimals so 0.0065 and 0.0017 are not flattened. */
export const RATE_KEYS = new Set(["unsupported", "invalid_ids"]);
export const digitsFor = (key: string) => (RATE_KEYS.has(key) ? 4 : 3);
export const prettyLabel = (s: string) => s.replace(/_/g, " ");
export const shortHash = (h?: string | null) => (h ? `${h.slice(0, 8)}…${h.slice(-4)}` : "—");
export const date = (iso?: string | null) => (iso ? iso.replace("T", " ").slice(0, 16) + " UTC" : "—");

/** Headline metrics shown as before/after cards (the verified 200-example table, in report order). */
export const HEADLINE_METRICS = ["schema", "json_strict", "rel_macro_f1", "claim_f1", "attr_recall", "status_acc",
  "contra_f1", "contra_pair_f1", "unsupported", "invalid_ids", "confidence"] as const;

export function delta(base: number | null | undefined, tm: number | null | undefined, higher: boolean) {
  if (base == null || tm == null) return { value: null as number | null, better: null as boolean | null };
  const d = tm - base;
  return { value: d, better: d === 0 ? null : higher ? d > 0 : d < 0 };
}

export function reconstructionToMarkdown(r: any, title: string): string {
  if (!r) return `# ${title}\n\nNo reconstruction.\n`;
  const ids = (x: string[]) => (x ?? []).join(", ");
  return [
    `# ${title}`, "", `**Research question:** ${r.research_question}`, "", `**Overall confidence:** ${r.overall_confidence}`, "",
    "## Main claims", ...(r.main_claims ?? []).map((c: any) => `- [${c.evidence_status}] ${c.claim} (${ids(c.source_ids)})`), "",
    "## Relationships", ...(r.relationships ?? []).map((x: any) => `- ${x.source_id} **${x.relationship}** ${x.target_id}: ${x.explanation}`), "",
    "## Contradictions", ...(r.contradictions ?? []).map((x: any) => `- ${x.description} (${ids(x.source_ids)})`), "",
    "## Limitations", ...(r.limitations ?? []).map((x: any) => `- ${x.limitation} (${ids(x.source_ids)})`), "",
    "## Research progression", ...(r.research_progression ?? []).map((x: any) => `${x.step}. ${x.source_id}: ${x.description}`), "",
    "## Unresolved questions", ...(r.unresolved_questions ?? []).map((x: any) => `- ${x.question} (${ids(x.source_ids)})`), "",
  ].join("\n");
}

export function download(filename: string, content: string, type = "application/json") {
  const url = URL.createObjectURL(new Blob([content], { type }));
  const a = document.createElement("a");
  a.href = url; a.download = filename; a.click();
  URL.revokeObjectURL(url);
}
