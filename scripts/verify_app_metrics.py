"""Check that the Evaluation Center (as rendered in a browser) shows the scored 200-example values.

  python scripts/verify_app_metrics.py      # both dev servers must be running (API :8000, Vite :5173)

Reads reports/{baseline,threadmind}_results.json, formats each value the way the report does
(round half up; 4 decimals for rate metrics, 3 otherwise), and compares it with the
"All metrics" table cell in the page. Writes reports/app_metric_check.json. Exit 1 on any mismatch.
"""
from __future__ import annotations

import json
import os
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ROWS = [  # (UI label, path in results.json, decimals)
    ("JSON parse success", ("json_validity_lenient",), 3),
    ("Strict JSON validity", ("json_validity_strict",), 3),
    ("Schema validity", ("schema_validity",), 3),
    ("Relationship macro-F1", ("relationship_macro_f1",), 3),
    ("Relationship precision", ("relationship_micro", "precision"), 3),
    ("Relationship recall", ("relationship_micro", "recall"), 3),
    ("Claim extraction F1", ("claim_extraction", "f1"), 3),
    ("Evidence attribution precision", ("evidence_attribution_precision",), 3),
    ("Evidence attribution accuracy (recall)", ("evidence_attribution_accuracy",), 3),
    ("Evidence status accuracy", ("evidence_status_accuracy_on_matched",), 3),
    ("Contradiction F1 (example)", ("contradiction_detection_example", "f1"), 3),
    ("Contradiction F1 (pair)", ("contradiction_pairs", "f1"), 3),
    ("Unsupported claim rate", ("unsupported_claim_rate",), 4),
    ("Invalid source ID rate", ("hallucinated_id_rate",), 4),
    ("Confidence accuracy", ("overall_confidence_accuracy",), 3),
]


def fmt(v: float, d: int) -> str:
    return str(Decimal(repr(v)).quantize(Decimal(1).scaleb(-d), rounding=ROUND_HALF_UP))


def get(d, path):
    for p in path:
        d = d[p]
    return d


def main() -> int:
    res = {lab: json.loads((ROOT / f"reports/{lab}_results.json").read_text(encoding="utf-8"))["overall"]
           for lab in ("baseline", "threadmind")}
    out, bad = [], 0
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={"width": 1440, "height": 900})
        page.goto(os.environ.get("THREADMIND_BASE_URL", "http://127.0.0.1:5173").rstrip("/") + "/evaluation")
        table = page.get_by_role("table", name="Metric comparison")
        table.wait_for(timeout=20000)
        selected = page.get_by_label("Evaluation").input_value()
        for label, path, d in ROWS:
            row = table.locator("tr", has=page.locator("td", has_text=label)).first
            cells = row.locator("td").all_inner_texts()
            shown = {"baseline": cells[1].strip(), "threadmind": cells[2].strip()}
            want = {lab: fmt(get(res[lab], path), d) for lab in res}
            ok = shown == want
            bad += not ok
            out.append({"metric": label, "shown": shown, "expected": want, "ok": ok})
        b.close()
    report = {"page": "/evaluation", "selected_stage": selected, "rows": len(out), "mismatches": bad, "checks": out}
    (ROOT / "reports/app_metric_check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"stage={selected} rows={len(out)} mismatches={bad}")
    for c in out:
        if not c["ok"]:
            print("MISMATCH", c)
    return 1 if bad or selected != "full" else 0


if __name__ == "__main__":
    sys.exit(main())
