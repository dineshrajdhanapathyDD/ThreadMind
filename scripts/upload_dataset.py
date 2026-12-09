"""Prepare and upload the validated local seed to Adaption.

  python scripts/upload_dataset.py prepare            # local only: write the flat upload file
  python scripts/upload_dataset.py upload --execute   # creates a private dataset in your Adaption org
  python scripts/upload_dataset.py inspect            # free: dataset record, status, columns

Upload creates a dataset but is not listed by Adaption among credit-consuming operations.
It still requires --execute because it creates a resource.
"""
from __future__ import annotations

import argparse
import sys

import yaml
from _common import ROOT, setup_logging, show

from threadmind.adaption_workflow import dataset_id_for, dataset_info, file_sha256, upload, write_json
from threadmind.io import read_jsonl, write_jsonl
from threadmind.validation.checks import check_row

UPLOAD_FIELDS = ("example_id", "category", "domain", "prompt", "completion", "dataset_version", "is_synthetic")


def cfg() -> dict:
    return yaml.safe_load((ROOT / "config" / "adaption.yaml").read_text(encoding="utf-8"))["upload"]


def cmd_prepare(src: str) -> int:
    from threadmind.dataset.guards import assert_trainable, assert_trainable_path
    assert_trainable_path(ROOT / src)
    rows, parse_errors = read_jsonl(ROOT / src)
    assert_trainable(rows, "upload_dataset")           # held-out validation/benchmark rows must never be uploaded
    bad = [r["example_id"] for r in rows if any(i.level == "error" for i in check_row(r)[0])]
    if parse_errors or bad:
        print(f"Refusing: {len(parse_errors)} parse errors, {len(bad)} rows fail validation: {bad[:10]}")
        return 1
    out = ROOT / cfg()["source_file"]
    n = write_jsonl(out, ({k: r[k] for k in UPLOAD_FIELDS} for r in rows))
    write_json(ROOT / "reports" / "upload_prepared.json",
               {"source": src, "file": cfg()["source_file"], "rows": n, "sha256": file_sha256(out),
                "fields": list(UPLOAD_FIELDS)})
    print(f"wrote {n} rows to {out.relative_to(ROOT)}")
    return 0


def cmd_upload(execute: bool) -> int:
    c = cfg()
    if not execute:
        print(f"NOT RUN: would upload {c['source_file']} as '{c['name']}' (processing_mode={c['processing_mode']}). "
              f"Add --execute.")
        return 3
    r = upload(ROOT / c["source_file"], c["name"], key="seed", processing_mode=c["processing_mode"])
    show("upload", r.to_dict())
    return 0


def cmd_inspect() -> int:
    info = dataset_info(dataset_id_for("seed"))
    write_json(ROOT / "reports" / "seed_dataset_info.json", info)
    show("seed dataset", info)
    return 0


def main() -> int:
    setup_logging()
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["prepare", "upload", "inspect"])
    ap.add_argument("--source", default="data/synthetic/threadmind_research_100.jsonl")
    ap.add_argument("--execute", action="store_true")
    a = ap.parse_args()
    if a.action == "prepare":
        return cmd_prepare(a.source)
    if a.action == "upload":
        return cmd_upload(a.execute)
    return cmd_inspect()


if __name__ == "__main__":
    sys.exit(main())
