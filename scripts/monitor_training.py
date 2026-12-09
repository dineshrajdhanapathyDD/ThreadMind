"""Check or wait on an AutoScientist run (free).

  python scripts/monitor_training.py [--run-key threadmind-sft] [--wait]
Writes reports/training_run.json with the run record as returned by the API.
"""
from __future__ import annotations

import argparse
import sys

from _common import ROOT, setup_logging, show

from threadmind.adaption_client import get_client
from threadmind.adaption_workflow import load_state, now, write_json


def main() -> int:
    setup_logging()
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-key", default="threadmind-sft")
    ap.add_argument("--wait", action="store_true", help="poll until terminal state (up to 4 h)")
    a = ap.parse_args()
    run_id = load_state()["runs"][a.run_key]["run_id"]
    c = get_client()
    run = c.autoscientist.wait_for_completion(run_id) if a.wait else c.autoscientist.get(run_id)
    d = run.to_dict()
    write_json(ROOT / "reports" / "training_run.json", {"checked_at": now(), "run": d})
    show("AutoScientist run", {k: d.get(k) for k in ("id", "model", "status", "iterations_completed", "max_iterations",
                                                    "best_win_rate", "target_win_rate", "download_available",
                                                    "best_hyperparams", "error")})
    return 0


if __name__ == "__main__":
    sys.exit(main())
