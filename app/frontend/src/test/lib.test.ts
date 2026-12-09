import { describe, expect, it } from "vitest";
import { delta, reconstructionToMarkdown } from "../lib/format";
import { buildGraph, contradictionPairs, layoutPositions } from "../lib/graph";
import { invalidSourceIds, parseResearchInput } from "../lib/parse";
import { recon, records } from "./fixtures";

describe("parseResearchInput", () => {
  it("parses an object with records", () => {
    const r = parseResearchInput(JSON.stringify({ records }));
    expect(r.records).toHaveLength(3);
    expect(r.errors).toEqual([]);
    expect(r.format).toBe("json-object");
  });
  it("parses JSONL records", () => {
    const r = parseResearchInput(records.map((x) => JSON.stringify(x)).join("\n"));
    expect(r.format).toBe("jsonl");
    expect(r.records.map((x) => x.id)).toEqual(["P001", "P002", "P003"]);
  });
  it("parses a dataset row with a string completion", () => {
    const r = parseResearchInput(JSON.stringify({ records, completion: JSON.stringify(recon) }));
    expect(r.reconstruction?.research_question).toBe("Does it work?");
  });
  it("reports records without id or text", () => {
    const r = parseResearchInput(JSON.stringify([{ text: "no id here" }, { id: "P002" }]));
    expect(r.records).toHaveLength(0);
    expect(r.errors.length).toBe(2);
  });
  it("rejects invalid input", () => {
    expect(parseResearchInput("not json at all").format).toBe("invalid");
    expect(parseResearchInput("   ").format).toBe("empty");
  });
});

describe("invalidSourceIds", () => {
  it("finds references to records that were not supplied", () => {
    expect(invalidSourceIds(recon, records)).toEqual(["P004", "P099"]);
  });
});

describe("knowledge graph", () => {
  it("creates one node per record and one edge per valid relationship", () => {
    const g = buildGraph(records, recon);
    expect(g.nodes.map((n) => n.id)).toEqual(["P001", "P002", "P003"]);
    expect(g.edges).toHaveLength(2);
    expect(g.droppedEdges).toBe(1);
    expect(g.edges[0]).toMatchObject({ source: "P002", target: "P001", label: "contradicts" });
  });
  it("filters hidden relationship types", () => {
    const g = buildGraph(records, recon, { hidden: new Set(["critiques"]) });
    expect(g.edges.map((e) => e.label)).toEqual(["contradicts"]);
  });
  it("highlights contradiction paths and search matches", () => {
    const g = buildGraph(records, recon, { highlightContradictions: true, search: "commentary" });
    expect(g.nodes.find((n) => n.id === "P001")!.data.inContradiction).toBe(true);
    expect(g.nodes.find((n) => n.id === "P003")!.data.inContradiction).toBe(false);
    expect(g.nodes.find((n) => n.id === "P003")!.data.matched).toBe(true);
    expect(g.edges.find((e) => e.label === "contradicts")!.animated).toBe(true);
    expect(contradictionPairs(recon).has("P001|P002")).toBe(true);
  });
  it("lays out records chronologically and deterministically", () => {
    const p = layoutPositions(records);
    expect(p.P001.x).toBeLessThan(p.P002.x);
    expect(layoutPositions(records)).toEqual(p);
  });
});

describe("format", () => {
  it("computes deltas with direction", () => {
    expect(delta(0.5, 0.9, true)).toMatchObject({ better: true });
    expect(delta(0.0, 0.02, false)).toMatchObject({ better: false });
    expect(delta(0.5, null, true).value).toBeNull();
  });
  it("renders a reconstruction as markdown", () => {
    const md = reconstructionToMarkdown(recon, "T");
    expect(md).toContain("## Main claims");
    expect(md).toContain("P002 **contradicts** P001");
  });
});

describe("number formatting matches the reports", () => {
  it("rounds half away from zero on the decimal value", async () => {
    const { num, digitsFor } = await import("../lib/format");
    expect(num(0.9245)).toBe("0.925");
    expect(num(0.3955)).toBe("0.396");
    expect(num(0.0065, digitsFor("unsupported"))).toBe("0.0065");
    expect(num(0.0017 - 0.0065, 4)).toBe("-0.0048");
  });
});
