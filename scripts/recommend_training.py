"""Free AutoScientist hyperparameter recommendation for a recorded dataset.

  python scripts/recommend_training.py --dataset-key adapted [--model MODEL_ID]
Writes reports/training_recommendation.json. Launches nothing.
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone

from _common import ROOT, setup_logging, show

from threadmind.adaption_workflow import dataset_id_for, dataset_info, recommend_hyperparams, write_json


def main() -> int:
    setup_logging()
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset-key", default="adapted", help="key in reports/adaption_state.json")
    ap.add_argument("--model", default=None)
    a = ap.parse_args()
    dsid = dataset_id_for(a.dataset_key)
    info = dataset_info(dsid)
    rec = recommend_hyperparams(dsid, a.model).to_dict()
    out = {"retrieved_at": datetime.now(timezone.utc).isoformat(), "dataset_key": a.dataset_key, "dataset_id": dsid,
           "dataset_row_count": info["dataset"].get("row_count"),
           "configured_column_mapping": info["dataset"].get("configured_column_mapping"),
           "requested_model": a.model, "recommendation": rec}
    suffix = (a.model or "default").replace("/", "_")
    write_json(ROOT / "reports" / "recommendations" / f"{a.dataset_key}__{suffix}.json", out)
    write_json(ROOT / "reports" / "training_recommendation.json", out)
    show("training recommendation", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
