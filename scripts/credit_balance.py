"""Record the team credit balance (free) to reports/credit_ledger.jsonl.

The SDK has no balance endpoint. The documented `available_credits` field of a free
`datasets.invent(..., estimate=True)` call is used; it creates and charges nothing.
Token counts are NOT available for dataset or training operations through the SDK
(only Responses/Chat inference returns `usage`), so this ledger tracks credits only.

  python scripts/credit_balance.py --label "before invent"
"""
from __future__ import annotations

import argparse
import json
import sys

from _common import ROOT, setup_logging

from threadmind.adaption_client import get_client
from threadmind.adaption_workflow import now

LEDGER = ROOT / "reports" / "credit_ledger.jsonl"


def read_balance() -> float:
    r = get_client().datasets.invent(rows=10, estimate=True, name="threadmind-balance-check",
                                     dataset_prompt="Balance check for ThreadMind scientific research reconstruction data.")
    if r.id is not None:  # an estimate must never create a dataset
        raise RuntimeError(f"estimate unexpectedly returned dataset id {r.id}")
    return float(r.available_credits)


def main() -> int:
    setup_logging()
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    a = ap.parse_args()
    bal = read_balance()
    prev = None
    if LEDGER.exists():
        lines = [json.loads(x) for x in LEDGER.read_text(encoding="utf-8").splitlines() if x.strip()]
        prev = lines[-1]["available_credits"] if lines else None
    entry = {"at": now(), "label": a.label, "available_credits": bal,
             "change_since_previous": None if prev is None else round(bal - prev, 4),
             "source": "datasets.invent(estimate=True).available_credits (Adaption actual balance)"}
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    with LEDGER.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")
    print(json.dumps(entry, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
