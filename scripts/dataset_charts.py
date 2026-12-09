"""Local dataset charts as a self-contained HTML file (inline SVG, no extra dependencies).

These are LOCAL ThreadMind charts. They are not Adaption Visualize output.

  python scripts/dataset_charts.py [--stats reports/dataset_statistics.json]
                                   [--validation reports/dataset_validation.json]
                                   [--out reports/charts/dataset_report.html]
"""
from __future__ import annotations

import argparse
import html
import json
import sys

from _common import ROOT, setup_logging


def bar_svg(title: str, data: dict[str, float], width: int = 640) -> str:
    if not data:
        return f"<h3>{html.escape(title)}</h3><p>No data.</p>"
    items = sorted(data.items(), key=lambda kv: -kv[1])
    bar_h, gap, label_w = 22, 6, 230
    vmax = max(v for _, v in items) or 1
    h = len(items) * (bar_h + gap) + 10
    rows = []
    for i, (k, v) in enumerate(items):
        y = i * (bar_h + gap) + 5
        w = (width - label_w - 60) * v / vmax
        rows.append(f'<text x="{label_w - 8}" y="{y + 16}" text-anchor="end" font-size="13">{html.escape(str(k))}</text>'
                    f'<rect x="{label_w}" y="{y}" width="{w:.1f}" height="{bar_h}" fill="#3b6ea5"/>'
                    f'<text x="{label_w + w + 6:.1f}" y="{y + 16}" font-size="13">{v:g}</text>')
    return f'<h3>{html.escape(title)}</h3><svg width="{width}" height="{h}" role="img">{"".join(rows)}</svg>'


def main() -> int:
    setup_logging()
    ap = argparse.ArgumentParser()
    ap.add_argument("--stats", default="reports/dataset_statistics.json")
    ap.add_argument("--validation", default="reports/dataset_validation.json")
    ap.add_argument("--out", default="reports/charts/dataset_report.html")
    a = ap.parse_args()
    s = json.loads((ROOT / a.stats).read_text(encoding="utf-8"))
    v = json.loads((ROOT / a.validation).read_text(encoding="utf-8"))
    missing = {k: n for k, n in v.get("errors_by_code", {}).items() if k in ("missing_field", "record_field")}
    dup = {"exact duplicate ids": v["errors_by_code"].get("duplicate_example_id", 0),
           "exact duplicate prompts": v["errors_by_code"].get("duplicate_prompt", 0),
           "near duplicates (Jaccard >= 0.85)": len(v.get("near_duplicates", []))}
    val = {"rows passing automatic checks": v["rows_passing_automatic_checks"], "rows with errors": v["rows_with_errors"],
           "human review: accepted": v["human_review"].get("accept", 0),
           "human review: unreviewed": v["human_review"].get("unreviewed", 0)}
    parts = [
        f"<h1>ThreadMind dataset report (local)</h1><p>Dataset: {html.escape(s['dataset'])} | rows: {s['rows']} | "
        f"statistics computed {html.escape(s['computed_at'])} | validation {html.escape(v['validated_at'])}</p>"
        "<p><b>These charts are produced locally by ThreadMind scripts. They are not Adaption Visualize output.</b></p>",
        bar_svg("Task category", s["category_distribution"]),
        bar_svg("Scientific domain", s["domain_distribution"]),
        bar_svg("Relationship label (count of relationships)", s["relationship_label_distribution"]),
        bar_svg("Evidence status (count of claims)", s["evidence_status_distribution"]),
        bar_svg("Overall confidence", s["overall_confidence_distribution"]),
        bar_svg("Missing fields (validator errors)", missing or {"none found": 0}),
        bar_svg("Duplicates", dup),
        bar_svg("Validation results", val),
        bar_svg("Validator errors by code", v.get("errors_by_code") or {"no errors": 0}),
    ]
    out = ROOT / a.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("<!doctype html><meta charset='utf-8'><title>ThreadMind dataset report</title>"
                   "<body style='font-family:system-ui;max-width:760px;margin:24px'>" + "".join(parts) + "</body>",
                   encoding="utf-8")
    print(f"wrote {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
