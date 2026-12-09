import { render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { KnowledgeGraph } from "../components/KnowledgeGraph";
import { MetricTable } from "../components/MetricTable";
import { METRICS } from "../lib/format";
import { ReconstructionView, SourceBanner } from "../components/Reconstruction";
import { fullStage, pairedStage, recon, records } from "./fixtures";

describe("MetricTable", () => {
  it("renders baseline and ThreadMind metrics with differences", () => {
    render(<MetricTable stage={pairedStage} />);
    const row = screen.getByText("Relationship macro-F1").closest("tr")!;
    expect(within(row).getByText("0.500")).toBeInTheDocument();
    expect(within(row).getByText("0.900")).toBeInTheDocument();
    expect(within(row).getByText("+0.400")).toBeInTheDocument();
    expect(within(row).getByText("(improved)")).toBeInTheDocument();
  });
  it("marks a higher unsupported claim rate as worse", () => {
    const worse = { ...pairedStage, threadmind: { ...pairedStage.threadmind, metrics: { ...pairedStage.threadmind.metrics, unsupported: 0.05 } } };
    render(<MetricTable stage={worse} />);
    const row = screen.getByText("Unsupported claim rate").closest("tr")!;
    expect(within(row).getByText("+0.0400")).toBeInTheDocument();
    expect(within(row).getByText("(worse)")).toBeInTheDocument();
  });
  it("shows 'not available' instead of numbers for a run without results", () => {
    render(<MetricTable stage={fullStage} />);
    expect(screen.getAllByText("not available").length).toBe(METRICS.length);
    expect(screen.queryByText("0.900")).toBeNull();
  });
});

describe("Reconstruction views", () => {
  it("labels recorded outputs as demo, not live", () => {
    render(<SourceBanner analysis={{ records, reconstruction: recon, source: "threadmind", label: "TM-BENCH-0081 · recorded" }} />);
    expect(screen.getByText(/Demo mode · recorded output/)).toBeInTheDocument();
    expect(screen.getByText(/not a new live inference/)).toBeInTheDocument();
  });
  it("renders all reconstruction sections and flags invalid source IDs", () => {
    render(<ReconstructionView analysis={{ records, reconstruction: recon, source: "imported", label: "x" }} />);
    expect(screen.getByText("Does it work?")).toBeInTheDocument();
    expect(screen.getByText(/Main claims \(4\)/)).toBeInTheDocument();
    expect(screen.getByText(/Invalid source references: P004, P099/)).toBeInTheDocument();
    for (const h of ["Contradictions (1)", "Limitations (0)", "Research progression (1)", "Unresolved questions (0)"]) {
      expect(screen.getByText(h)).toBeInTheDocument();
    }
  });
});

describe("KnowledgeGraph", () => {
  it("renders controls for search, filters, contradictions and reset", () => {
    vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(500);
    vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(800);
    render(<KnowledgeGraph analysis={{ records, reconstruction: recon, source: "gold", label: "g" }} />);
    expect(screen.getByLabelText("Search nodes")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Highlight contradictions/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Reset layout/ })).toBeInTheDocument();
    const filters = screen.getByRole("group", { name: "Relationship filters" });
    expect(within(filters).getAllByRole("button")).toHaveLength(9);
    expect(within(filters).getByRole("button", { name: /extends/ })).toBeDisabled();
    expect(screen.getByText(/1 relationship\(s\) reference records that are not supplied/)).toBeInTheDocument();
  });
});

describe("Layout", () => {
  it("has a mobile menu button and all eleven navigation items", async () => {
    vi.stubGlobal("fetch", vi.fn(() => Promise.reject(new Error("offline"))));
    const { AppProvider } = await import("../state");
    const { AppRoutes } = await import("../App");
    render(<AppProvider><MemoryRouter initialEntries={["/settings"]} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}><AppRoutes /></MemoryRouter></AppProvider>);
    expect(screen.getByRole("button", { name: "Open menu" })).toBeInTheDocument();
    const nav = screen.getByRole("navigation", { name: "Main" });
    expect(within(nav).getAllByRole("link")).toHaveLength(11);
    // GETs retry network errors with backoff (~0.5 + 1 + 2 s) before the error is shown
    expect(await screen.findByText("API not reachable", {}, { timeout: 8000 })).toBeInTheDocument();
    vi.unstubAllGlobals();
  }, 12000);
});
