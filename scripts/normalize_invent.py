"""Normalize and validate the Adaption Invent download (local, free).

  python scripts/normalize_invent.py
Reads data/raw/invent/<dataset_id>.jsonl (unchanged), writes
  data/processed/invent_v0.1/threadmind_invent_v0.1.normalized.jsonl  (all normalized rows)
  data/processed/invent_v0.1/threadmind_invent_v0.1.valid.jsonl       (rows passing the validator)
  reports/invent_normalization.json
"""
from __future__ import annotations

import sys
from collections import Counter

from _common import ROOT, setup_logging, show

from threadmind.adaption_workflow import dataset_id_for, file_sha256, now, write_json
from threadmind.dataset.invent_normalize import normalize_rows
from threadmind.io import read_jsonl, write_jsonl
from threadmind.validation.checks import check_row, dataset_checks

VERSION = "threadmind-invent-v0.1"


def main() -> int:
    setup_logging()
    dsid = dataset_id_for("invent")
    raw_path = ROOT / "data" / "raw" / "invent" / f"{dsid}.jsonl"
    raw, perr = read_jsonl(raw_path)
    kept, rejected = normalize_rows(raw, dsid, VERSION)
    out_dir = ROOT / "data" / "processed" / "invent_v0.1"
    write_jsonl(out_dir / "threadmind_invent_v0.1.normalized.jsonl", kept)
    errors_by_code: Counter = Counter()
    failing: dict[str, list[str]] = {}
    for row in kept:
        errs = [i for i in check_row(row)[0] if i.level == "error"]
        for e in errs:
            errors_by_code[e.code] += 1
        if errs:
            failing[row["example_id"]] = [f"{e.code}: {e.message}" for e in errs[:4]]
    valid = [r for r in kept if r["example_id"] not in failing]
    ds_issues, near = dataset_checks(valid)
    write_jsonl(out_dir / "threadmind_invent_v0.1.valid.jsonl", valid)
    transforms = Counter(t for r in kept for t in r["normalization_log"])
    report = {"generated_at": now(), "source_dataset_id": dsid, "raw_file": str(raw_path.relative_to(ROOT)),
              "raw_sha256": file_sha256(raw_path), "raw_rows": len(raw), "raw_parse_errors": len(perr),
              "rejected_before_validation": len(rejected),
              "rejection_reasons": Counter(r["reason"].split(":")[0] for r in rejected).most_common(),
              "normalized_rows": len(kept), "rows_with_transformations": sum(bool(r["normalization_log"]) for r in kept),
              "transformations": transforms.most_common(), "validator_errors_by_code": errors_by_code.most_common(),
              "rows_passing_validator": len(valid), "near_duplicates_among_valid": len(near),
              "dataset_level_errors": [i.to_dict() for i in ds_issues if i.level == "error"][:10],
              "failing_examples": dict(list(failing.items())[:15]), "rejected": rejected,
              "note": "Raw Invent file is unchanged. Valid rows still need human review before training."}
    write_json(ROOT / "reports" / "invent_normalization.json", report)
    show("Invent normalization", {k: v for k, v in report.items() if k not in ("failing_examples", "rejected")})
    return 0


if __name__ == "__main__":
    sys.exit(main())
