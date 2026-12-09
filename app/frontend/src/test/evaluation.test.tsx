import { render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import type { Snapshot, Stage } from "../types";
import { pairedStage } from "./fixtures";

const full: Stage = {
  stage: "full", paired: true,
  baseline: { ...pairedStage.baseline, examples: 200, metrics: { ...pairedStage.baseline.metrics, status_acc: 0.638, contra_pair_f1: 0.538 } },
  threadmind: { ...pairedStage.threadmind, examples: 200, metrics: { ...pairedStage.threadmind.metrics, status_acc: 0.928, contra_pair_f1: 0.925 } },
};
const snap = {
  evaluation: {
    stages: { smoke: pairedStage, short: pairedStage, full }, default_stage: "full",
    stage_labels: { smoke: "5 examples", short: "20 examples (historical)", full: "200 examples" },
    runs: [], kaggle_quota: null, short_error_counts: null, failure_examples: [], caveats: ["identity caveat"],
    full_error_counts: { baseline_status_errors: 143, threadmind_status_errors: 41, baseline_examples_with_rel_errors: 190,
      threadmind_examples_with_rel_errors: 19, baseline_examples_with_schema_errors: 124, threadmind_examples_with_schema_errors: 2 },
    methodology: { benchmark: "200 synthetic examples" }, limitations: ["Synthetic benchmark: not real documents."],
    remaining_errors: { source: "s", report: "r", generated_at: "t", hypothesis: "h", gold_status_rule: "rule",
      status_errors: { total: 41, by_variant: {}, direction: {} },
      groups: [{ id: "A", priority: "highest", title: "Failed replication status", count: "12 of 18", baseline: "15 of 18", detail: "d", examples: ["TM-BENCH-0081", "TM-BENCH-0090"] }] },
  },
} as unknown as Snapshot;

vi.mock("../state", () => ({ useApp: () => ({ snapshot: snap, loadDemo: vi.fn() }) }));
vi.mock("../lib/api", () => ({ api: { demoList: () => Promise.resolve([{ example_id: "TM-BENCH-0081" }]),
  demo: () => Promise.resolve({ example_id: "TM-BENCH-0081", category: "conflicting_findings", analysis: {} }) } }));

describe("EvaluationCenter", () => {
  it("opens on the 200-example evaluation with remaining errors, methodology and limitations", async () => {
    const { default: EvaluationCenter } = await import("../pages/EvaluationCenter");
    render(<MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}><EvaluationCenter /></MemoryRouter>);
    expect(screen.getByLabelText("Evaluation")).toHaveValue("full");
    expect(screen.getByText("Synthetic benchmark")).toBeInTheDocument();
    const cards = screen.getByTestId("metric-cards");
    expect(within(cards).getByText("Evidence status accuracy")).toBeInTheDocument();
    expect(within(cards).getByText("0.928")).toBeInTheDocument();
    expect(screen.getByText("Remaining errors (200-example stage)")).toBeInTheDocument();
    expect(screen.getByText("Failed replication status")).toBeInTheDocument();
    expect(await screen.findByRole("button", { name: "TM-BENCH-0081" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "TM-BENCH-0090" })).toBeNull(); // not in the demo set: plain text
    expect(screen.getByText("Methodology")).toBeInTheDocument();
    expect(screen.getByText("Synthetic benchmark: not real documents.")).toBeInTheDocument();
    expect(screen.queryByText(/Example-by-example/)).toBeNull();
  });
});
