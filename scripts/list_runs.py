"""List AutoScientist runs (read-only, free) and record them in reports/adaption_state.json.

  python scripts/list_runs.py
"""
from __future__ import annotations

import sys

from _common import ROOT, setup_logging, show

from threadmind.adaption_client import get_client
from threadmind.adaption_workflow import load_state, now, record, write_json


def main() -> int:
    setup_logging()
    runs = [r.to_dict() for r in get_client().autoscientist.list()]
    write_json(ROOT / "reports/autoscientist_runs.json", {"retrieved_at": now(), "runs": runs})
    known = {v.get("run_id") for v in load_state().get("runs", {}).values()}
    for r in runs:
        if r["id"] not in known:
            record("runs", "threadmind-sft" if not known else f"run-{r['id'][:8]}",
                   {"run_id": r["id"], "dataset_id": r.get("dataset_id"), "model": r.get("model"),
                    "status": r.get("status"), "created_at": r.get("created_at"),
                    "launched_by": "user (Adaption app or other client); discovered via autoscientist.list"})
            known.add(r["id"])
    show("AutoScientist runs", [{k: r.get(k) for k in ("id", "dataset_id", "model", "status", "created_at",
                                                      "training_method", "max_iterations", "target_win_rate",
                                                      "iterations_completed", "best_win_rate", "column_mapping",
                                                      "best_hyperparams", "error")} for r in runs])
    return 0


if __name__ == "__main__":
    sys.exit(main())
