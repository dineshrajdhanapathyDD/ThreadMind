"""Upload threadmind_train_v1.jsonl to Adaption in RAW mode and verify integrity.

  python scripts/upload_training_raw.py upload --execute   # uploads the exact local file (no adaptation)
  python scripts/upload_training_raw.py verify             # free: status, row count, download + compare

Raw mode (documented): "materializes it straight to a trainable dataset"; no Adaptive Data,
Blueprint, Expand or Invent runs. The local file is not modified; its SHA-256 is checked before
upload and again after.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys

from _common import ROOT, setup_logging, show

from threadmind.adaption_client import get_client
from threadmind.adaption_workflow import dataset_id_for, file_sha256, load_state, now, record, write_json
from threadmind.io import read_jsonl
from threadmind.validation.checks import check_row, dataset_checks

FILE = ROOT / "data/training/threadmind_train_v1.jsonl"
EXPECTED_SHA = "f499bf6e53fc3a27"
KEY = "train_v1_raw"
COLUMN_MAPPING = {"prompt": "prompt", "completion": "completion"}


def pre_checks() -> dict:
    from threadmind.dataset.guards import assert_trainable, assert_trainable_path
    assert_trainable_path(FILE)
    sha = file_sha256(FILE)
    rows, perr = read_jsonl(FILE)
    assert_trainable(rows, "upload_training_raw")      # held-out validation/benchmark rows must never be uploaded
    errs = sum(1 for r in rows if any(i.level == "error" for i in check_row(r)[0]))
    ds = [i for i in dataset_checks(rows)[0] if i.level == "error"]
    return {"sha256": sha, "sha_matches_step1": sha.startswith(EXPECTED_SHA), "rows": len(rows),
            "parse_errors": len(perr), "rows_with_errors": errs, "dataset_errors": len(ds)}


def cmd_upload(execute: bool) -> int:
    pc = pre_checks()
    show("pre-upload checks", pc)
    if not (pc["sha_matches_step1"] and pc["rows"] == 1020 and not pc["parse_errors"] and not pc["rows_with_errors"]
            and not pc["dataset_errors"]):
        print("REFUSING: local file does not match the validated Step 1 file.")
        return 1
    if KEY in load_state().get("datasets", {}):
        print(f"REFUSING: already uploaded as {load_state()['datasets'][KEY]['dataset_id']}.")
        return 1
    if not execute:
        print("NOT RUN: add --execute.")
        return 3
    at = now()
    r = get_client().datasets.upload_file(FILE, name="threadmind-train-v1", processing_mode="raw",
                                          column_mapping=COLUMN_MAPPING)
    d = r.to_dict()
    record("datasets", KEY, {"dataset_id": d["dataset_id"], "source": "local_upload_raw",
                             "file": str(FILE.relative_to(ROOT)), "sha256": pc["sha256"], "rows_local": pc["rows"],
                             "processing_mode": "raw", "column_mapping": COLUMN_MAPPING, "uploaded_at": at,
                             "upload_response": d})
    show("upload response", d)
    return 0


def _h(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def cmd_verify() -> int:
    c = get_client()
    dsid = dataset_id_for(KEY)
    st = c.datasets.wait_for_completion(dsid, timeout=1800)
    info = c.datasets.get(dsid).to_dict()
    out = ROOT / "data/training/uploaded" / f"{dsid}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    result: dict = {"dataset_id": dsid, "checked_at": now(), "status": st.status, "row_count_remote": info.get("row_count"),
                    "kind": info.get("kind"), "configured_column_mapping": info.get("configured_column_mapping"),
                    "error_data": info.get("error_data"), "local_sha256_after": file_sha256(FILE)}
    if st.status == "succeeded":
        with c.datasets.with_streaming_response.download(dsid, file_format="jsonl") as resp:
            resp.stream_to_file(out)
        remote, perr = read_jsonl(out)
        local, _ = read_jsonl(FILE)
        cols = sorted({k for r in remote for k in r})
        pcol = next((k for k in ("prompt", "original_prompt", "enhanced_prompt") if k in cols), None)
        ccol = next((k for k in ("completion", "original_completion", "enhanced_completion") if k in cols), None)
        lp = {_h(r["prompt"] + "\x00" + r["completion"]) for r in local}
        rp = {_h(str(r.get(pcol)) + "\x00" + str(r.get(ccol))) for r in remote} if pcol and ccol else set()
        result.update({"downloaded_file": str(out.relative_to(ROOT)), "downloaded_sha256": file_sha256(out),
                       "download_columns": cols, "remote_rows_downloaded": len(remote), "download_parse_errors": len(perr),
                       "prompt_column": pcol, "completion_column": ccol,
                       "pairs_identical_to_local": len(lp & rp), "local_pairs_missing_remotely": len(lp - rp),
                       "remote_pairs_not_in_local": len(rp - lp)})
        result["integrity_ok"] = (result["remote_rows_downloaded"] == 1020 and result["pairs_identical_to_local"] == 1020
                                  and not result["remote_pairs_not_in_local"])
    write_json(ROOT / "reports/train_v1_upload_verification.json", result)
    show("upload verification", result)
    return 0 if result.get("integrity_ok") else 1


def main() -> int:
    setup_logging()
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["upload", "verify"])
    ap.add_argument("--execute", action="store_true")
    a = ap.parse_args()
    return cmd_upload(a.execute) if a.action == "upload" else cmd_verify()


if __name__ == "__main__":
    sys.exit(main())
