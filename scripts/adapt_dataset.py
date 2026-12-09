"""Adaptive Data (with Blueprint) on the uploaded seed.

  python scripts/adapt_dataset.py quote [--trial]           # free estimate
  python scripts/adapt_dataset.py run --execute [--trial]   # PAID; requires a matching quote
  python scripts/adapt_dataset.py fetch                     # free: wait, download, revalidate, quality
  python scripts/adapt_dataset.py quote-augment --similar-rows N   # free estimate of datasets.augment

--trial limits the run to config adapt.trial_max_rows rows (job_specification.max_rows).
Downloads go to data/processed/adapted_v0.1/ and are revalidated row by row.
"""
from __future__ import annotations

import argparse
import json
import sys

import yaml
from _common import ROOT, setup_logging, show

from threadmind.adaption_client import get_client
from threadmind.adaption_workflow import (ApprovalError, adapt_params, dataset_id_for, download_dataset, evaluation,
                                          execute_adapt, file_sha256, now, quote_adapt, save_quote, wait_dataset,
                                          write_json)
from threadmind.dataset.adapted import rebuild_rows
from threadmind.io import read_jsonl, write_jsonl
from threadmind.validation.checks import check_row, dataset_checks

VERSION = "threadmind-adapted-v0.1"


def params(trial: bool) -> dict:
    c = yaml.safe_load((ROOT / "config" / "adaption.yaml").read_text(encoding="utf-8"))["adapt"]
    blueprint = (ROOT / c["blueprint_file"]).read_text(encoding="utf-8").strip()
    return adapt_params(c["column_mapping"], blueprint, c["recipes"],
                        max_rows=c["trial_max_rows"] if trial else None)


def cmd_quote(trial: bool) -> int:
    dsid = dataset_id_for("seed")
    r, path, op = quote_adapt(dsid, params(trial))
    d = r.to_dict()
    summary = {"operation": f"datasets.adapt(estimate=True){' trial' if trial else ''}", "dataset_id": dsid,
               "estimated_credits_consumed": d.get("estimatedCreditsConsumed", d.get("estimated_credits_consumed")),
               "estimated_minutes": d.get("estimatedMinutes", d.get("estimated_minutes")),
               "label": "Adaption quote, not consumption", "quote_file": str(path.relative_to(ROOT)), "op": op}
    est_file = ROOT / "reports" / "adaption_cost_estimate.json"
    allq = json.loads(est_file.read_text(encoding="utf-8")) if est_file.exists() else {}
    allq["adapt_trial" if trial else "adapt_full"] = summary
    write_json(est_file, allq)
    show("Adaptive Data estimate", summary)
    return 0


def cmd_run(trial: bool, execute: bool) -> int:
    try:
        r = execute_adapt(dataset_id_for("seed"), params(trial), approved=execute,
                          key="adapted_trial" if trial else "adapted")
    except ApprovalError as exc:
        print(f"NOT RUN: {exc}")
        return 3
    show("Adaptive Data started", r.to_dict())
    return 0


def cmd_fetch() -> int:
    dsid = dataset_id_for("adapted")
    st = wait_dataset(dsid)
    show("status", st.to_dict())
    if st.status not in ("succeeded", "failed"):
        return 1
    raw = ROOT / "data" / "processed" / "adapted_v0.1" / f"{dsid}_raw.jsonl"
    download_dataset(dsid, raw)
    return cmd_process(st.status)


def cmd_process(status: str = "succeeded") -> int:
    """Rebuild + revalidate from the already-downloaded raw file (local, free)."""
    dsid = dataset_id_for("adapted")
    raw = ROOT / "data" / "processed" / "adapted_v0.1" / f"{dsid}_raw.jsonl"
    downloaded, perr = read_jsonl(raw)
    seed, _ = read_jsonl(ROOT / "data" / "synthetic" / "threadmind_research_100.jsonl")
    rows, summary = rebuild_rows(downloaded, seed, VERSION)
    out = ROOT / "data" / "processed" / "adapted_v0.1" / "threadmind_adapted_v0.1.jsonl"
    write_jsonl(out, rows)
    failing: dict[str, list[str]] = {}
    for row in rows:
        errs = [f"{i.code}: {i.message}" for i in check_row(row)[0] if i.level == "error"]
        if errs:
            failing[row["example_id"]] = errs[:5]
    ds_issues, near = dataset_checks(rows)
    passed = [r for r in rows if r["example_id"] not in failing]
    write_jsonl(ROOT / "data" / "processed" / "adapted_v0.1" / "threadmind_adapted_v0.1.valid.jsonl", passed)
    try:
        quality = evaluation(dsid).to_dict()
    except Exception as exc:
        quality = {"error": f"{type(exc).__name__}: {str(exc)[:200]}"}
    report = {"dataset_id": dsid, "status": status, "fetched_at": now(), "raw_file": str(raw.relative_to(ROOT)),
              "raw_sha256": file_sha256(raw), "parse_errors": len(perr), **summary,
              "rows_passing_validation": len(passed), "rows_failing_validation": len(failing),
              "failing_examples": dict(list(failing.items())[:20]),
              "dataset_level_errors": [i.to_dict() for i in ds_issues if i.level == "error"][:20],
              "near_duplicates": near[:20], "adaption_quality_evaluation": quality,
              "note": "Failing rows are excluded from training, not patched."}
    write_json(ROOT / "reports" / "adapted_validation.json", report)
    show("adapted dataset validation", {k: v for k, v in report.items() if k not in ("failing_examples",)})
    return 0


def cmd_quote_augment(similar: int, domain: int, general: int) -> int:
    dsid = dataset_id_for("seed")
    p = {"dataset_id": dsid, "similar_rows": similar, "domain_rows": domain, "general_rows": general,
         "training_type": "instruction_dataset"}
    r = get_client().datasets.augment(dsid, similar_rows=similar, domain_rows=domain, general_rows=general,
                                      training_type="instruction_dataset", estimate=True)
    path = save_quote(f"augment-{similar}-{domain}-{general}", p, r)
    show("augment estimate (Adaption quote)", {"quote_file": str(path.relative_to(ROOT)), **r.to_dict()})
    return 0


def main() -> int:
    setup_logging()
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["quote", "run", "fetch", "process", "quote-augment"])
    ap.add_argument("--trial", action="store_true")
    ap.add_argument("--execute", action="store_true")
    ap.add_argument("--similar-rows", type=int, default=0)
    ap.add_argument("--domain-rows", type=int, default=0)
    ap.add_argument("--general-rows", type=int, default=0)
    a = ap.parse_args()
    if a.action == "quote":
        return cmd_quote(a.trial)
    if a.action == "run":
        return cmd_run(a.trial, a.execute)
    if a.action == "fetch":
        return cmd_fetch()
    if a.action == "process":
        return cmd_process()
    return cmd_quote_augment(a.similar_rows, a.domain_rows, a.general_rows)


if __name__ == "__main__":
    sys.exit(main())
