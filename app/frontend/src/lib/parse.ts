import type { Reconstruction, ResearchRecord } from "../types";

export interface ParseResult {
  records: ResearchRecord[];
  reconstruction: Reconstruction | null;
  errors: string[];
  format: "json-array" | "json-object" | "jsonl" | "empty" | "invalid";
}

const RECON_KEYS = ["research_question", "main_claims", "relationships"];

function isRecon(o: any): o is Reconstruction {
  return o && typeof o === "object" && RECON_KEYS.every((k) => k in o);
}

function toRecord(o: any, i: number, errors: string[]): ResearchRecord | null {
  if (!o || typeof o !== "object") { errors.push(`item ${i + 1} is not an object`); return null; }
  if (typeof o.id !== "string" || !o.id) { errors.push(`item ${i + 1} has no string "id"`); return null; }
  if (typeof o.text !== "string" || !o.text.trim()) { errors.push(`record ${o.id} has no "text"`); return null; }
  return { id: o.id, text: o.text, title: o.title ?? null, record_type: o.record_type ?? null,
           year: typeof o.year === "number" ? o.year : null, study_design: o.study_design, synthetic: o.synthetic };
}

/**
 * Accepts: a JSON array of records; an object {records: [...], reconstruction?: {...}};
 * a dataset row {records, completion}; a bare reconstruction; or JSONL (one record per line).
 */
export function parseResearchInput(text: string): ParseResult {
  const errors: string[] = [];
  const t = text.trim();
  if (!t) return { records: [], reconstruction: null, errors: ["input is empty"], format: "empty" };
  let parsed: any;
  let format: ParseResult["format"];
  try {
    parsed = JSON.parse(t);
    format = Array.isArray(parsed) ? "json-array" : "json-object";
  } catch {
    const lines = t.split(/\r?\n/).filter((l) => l.trim());
    const items: any[] = [];
    lines.forEach((l, i) => { try { items.push(JSON.parse(l)); } catch { errors.push(`line ${i + 1} is not valid JSON`); } });
    if (errors.length && !items.length) return { records: [], reconstruction: null, errors, format: "invalid" };
    parsed = items.length === 1 && items[0]?.records ? items[0] : items;
    format = "jsonl";
  }
  let rawRecords: any[] = [];
  let recon: Reconstruction | null = null;
  if (Array.isArray(parsed)) rawRecords = parsed;
  else if (isRecon(parsed)) recon = parsed;
  else if (parsed && typeof parsed === "object") {
    rawRecords = Array.isArray(parsed.records) ? parsed.records : [];
    const c = parsed.reconstruction ?? parsed.completion;
    if (typeof c === "string") { try { recon = JSON.parse(c); } catch { errors.push("completion is not valid JSON"); } }
    else if (isRecon(c)) recon = c;
    if (!rawRecords.length && !recon) errors.push('object has neither "records" nor a reconstruction');
  }
  const records = rawRecords.map((o, i) => toRecord(o, i, errors)).filter(Boolean) as ResearchRecord[];
  return { records, reconstruction: recon, errors, format };
}

/** Source IDs cited by a reconstruction that are not among the supplied records. */
export function invalidSourceIds(recon: Reconstruction | null, records: ResearchRecord[]): string[] {
  if (!recon) return [];
  const ids = new Set(records.map((r) => r.id));
  const refs = new Set<string>();
  recon.main_claims?.forEach((c) => c.source_ids?.forEach((s) => refs.add(s)));
  recon.relationships?.forEach((r) => { refs.add(r.source_id); refs.add(r.target_id); });
  recon.contradictions?.forEach((c) => c.source_ids?.forEach((s) => refs.add(s)));
  return [...refs].filter((r) => r && !ids.has(r)).sort();
}
