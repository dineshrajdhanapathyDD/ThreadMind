"""Validate a ThreadMind JSONL dataset and refresh the human review queue.

Usage:
    python scripts/validate_dataset.py [path.jsonl] [--report reports/dataset_validation.json]
                                       [--review data/review/review_queue.csv]
Exit code 0 when there are no errors, 1 otherwise.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from threadmind.io import read_jsonl  # noqa: E402
from threadmind.validation.checks import check_row, dataset_checks  # noqa: E402
from threadmind.validation.review import write_review  # noqa: E402

log = logging.getLogger("validate_dataset")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("path", type=Path, nargs="?", default=ROOT / "data" / "synthetic" / "threadmind_research_100.jsonl")
    ap.add_argument("--report", type=Path, default=ROOT / "reports" / "dataset_validation.json")
    ap.add_argument("--review", type=Path, default=ROOT / "data" / "review" / "review_queue.csv")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    rows, parse_errors = read_jsonl(args.path)
    issues = []
    for row in rows:
        row_issues, _ = check_row(row)
        issues.extend(row_issues)
    ds_issues, near_dups = dataset_checks(rows)
    issues.extend(ds_issues)

    per_row: dict[str, dict[str, list[str]]] = {}
    for i in issues:
        bucket = per_row.setdefault(i.example_id, {"errors": [], "warnings": []})
        bucket["errors" if i.level == "error" else "warnings"].append(f"{i.code}: {i.message}")
    review_counts = write_review(args.review, rows, per_row)

    errors = [i for i in issues if i.level == "error"]
    warnings = [i for i in issues if i.level == "warning"]
    failed_rows = sorted({i.example_id for i in errors})
    report = {
        "dataset": str(args.path.relative_to(ROOT) if args.path.is_relative_to(ROOT) else args.path),
        "validated_at": datetime.now(timezone.utc).isoformat(),
        "rows": len(rows),
        "json_parse_errors": [{"line": ln, "error": msg} for ln, msg in parse_errors],
        "rows_with_errors": len(failed_rows),
        "rows_passing_automatic_checks": len(rows) - len(failed_rows),
        "error_count": len(errors),
        "warning_count": len(warnings),
        "errors_by_code": dict(Counter(i.code for i in errors)),
        "warnings_by_code": dict(Counter(i.code for i in warnings)),
        "near_duplicates": near_dups,
        "human_review": review_counts,
        "note": ("Automatic checks test structure and internal consistency only. A row is scientifically "
                 "acceptable only after a human reviewer marks it 'accept' in the review CSV."),
        "issues": [i.to_dict() for i in issues],
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    log.info("rows=%d parse_errors=%d rows_with_errors=%d errors=%d warnings=%d near_dups=%d",
             len(rows), len(parse_errors), len(failed_rows), len(errors), len(warnings), len(near_dups))
    log.info("human review: %s", review_counts)
    log.info("report: %s | review queue: %s", args.report, args.review)
    return 0 if not errors and not parse_errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
