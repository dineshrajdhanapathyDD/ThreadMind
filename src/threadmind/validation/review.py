"""Human review queue.

The validator writes one CSV row per example. Reviewers fill `reviewer`, `verdict`
(accept | fix | reject) and `notes`. Re-running the validator keeps existing reviewer
entries and only refreshes the automatic columns.
"""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

FIELDS = ["example_id", "category", "domain", "auto_status", "errors", "warnings",
          "review_priority", "reviewer", "verdict", "notes"]
VERDICTS = {"", "accept", "fix", "reject"}


def load_review(path: Path) -> dict[str, dict[str, str]]:
    if not path.exists():
        return {}
    with path.open(newline="", encoding="utf-8") as fh:
        return {r["example_id"]: r for r in csv.DictReader(fh)}


def write_review(path: Path, rows: list[dict[str, Any]], auto: dict[str, dict[str, Any]]) -> dict[str, int]:
    """Merge automatic results into the review CSV. Returns verdict counts."""
    existing = load_review(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    counts = {"accept": 0, "fix": 0, "reject": 0, "unreviewed": 0, "invalid_verdict": 0}
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        for row in rows:
            eid = row["example_id"]
            a = auto.get(eid, {})
            prev = existing.get(eid, {})
            verdict = (prev.get("verdict") or "").strip().lower()
            if verdict not in VERDICTS:
                counts["invalid_verdict"] += 1
            elif verdict:
                counts[verdict] += 1
            else:
                counts["unreviewed"] += 1
            priority = "high" if a.get("errors") else ("medium" if a.get("warnings") else "normal")
            w.writerow({
                "example_id": eid, "category": row.get("category", ""), "domain": row.get("domain", ""),
                "auto_status": "fail" if a.get("errors") else "pass",
                "errors": "; ".join(a.get("errors", []))[:2000],
                "warnings": "; ".join(a.get("warnings", []))[:2000],
                "review_priority": priority,
                "reviewer": prev.get("reviewer", ""), "verdict": prev.get("verdict", ""), "notes": prev.get("notes", ""),
            })
    return counts
