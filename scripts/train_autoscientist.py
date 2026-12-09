"""Launch AutoScientist SFT (PAID). The API has no cost estimate for training.

The exact configuration lives in config/autoscientist_train_v1.json (create_kwargs).

Step 0 (free): show and sanity-check the configuration
  python scripts/train_autoscientist.py check
Step 1 (free): record the cost you saw in the Adaption app
  python scripts/train_autoscientist.py prepare --app-cost "N credits shown in app on YYYY-MM-DD"
Step 2 (PAID): launch exactly that configuration
  python scripts/train_autoscientist.py launch --execute
"""
from __future__ import annotations

import argparse
import json
import sys

from _common import ROOT, setup_logging, show

from threadmind.adaption_workflow import (ApprovalError, execute_training, load_state, params_hash, read_json,
                                          save_training_quote)

CONFIG = ROOT / "config" / "autoscientist_train_v1.json"


def load_kwargs() -> dict:
    return json.loads(CONFIG.read_text(encoding="utf-8"))["create_kwargs"]


def check(kw: dict) -> list[str]:
    problems = []
    state = load_state()["datasets"].get("train_v1_raw", {})
    if kw["dataset_id"] != state.get("dataset_id"):
        problems.append("dataset_id differs from the verified raw upload in reports/adaption_state.json")
    ver = ROOT / "reports/train_v1_upload_verification.json"
    v = read_json(ver) if ver.exists() else {}
    if not v.get("integrity_ok"):
        problems.append("upload verification is missing or failed")
    cols = set(v.get("download_columns", []))
    for role, col in kw.get("column_mapping", {}).items():
        if col not in cols:
            problems.append(f"column_mapping.{role}='{col}' is not a column of the uploaded dataset {sorted(cols)}")
    models = read_json(ROOT / "reports/autoscientist_models.json")["models"]
    m = next((x for x in models if x["id"] == kw["model"]), None)
    if not m:
        problems.append(f"model {kw['model']} is not in the saved live model list")
    elif "sft" not in m["methods"]:
        problems.append(f"model {kw['model']} does not list sft")
    if v.get("remote_rows_downloaded", 0) < 1000:
        problems.append("fewer than 1,000 rows (SFT minimum)")
    return problems


def main() -> int:
    setup_logging()
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["check", "prepare", "launch"])
    ap.add_argument("--app-cost", default="")
    ap.add_argument("--execute", action="store_true")
    a = ap.parse_args()
    kw = load_kwargs()
    problems = check(kw)
    if a.action == "check":
        show("AutoScientist create kwargs (not launched)", {"create_kwargs": kw, "params_hash": params_hash(kw),
                                                            "problems": problems or "none"})
        return 1 if problems else 0
    if problems:
        print("REFUSING:", problems)
        return 1
    if a.action == "prepare":
        if not a.app_cost.strip():
            print("NOT SAVED: pass --app-cost with the training cost shown in the Adaption app.")
            return 3
        rec = read_json(ROOT / "reports/recommendations/train_v1_raw__Qwen_Qwen3.5-4B.json")
        path = save_training_quote(kw, rec, a.app_cost)
        show("saved for approval", {"file": str(path.relative_to(ROOT)), "create_kwargs": kw, "app_cost": a.app_cost})
        return 0
    try:
        run = execute_training(kw, approved=a.execute)
    except ApprovalError as exc:
        print(f"NOT RUN: {exc}")
        return 3
    show("AutoScientist run created", run.to_dict())
    return 0


if __name__ == "__main__":
    sys.exit(main())
