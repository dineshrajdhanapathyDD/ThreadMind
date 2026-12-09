"""Move adapted rows whose prompt is identical to an original seed row into a separate file.

Same input with two different target outputs is conflicting supervision. The decision on
which version to keep belongs to the user; this script only separates them.

  python scripts/split_adapted_conflicts.py
Writes data/training/threadmind_train_v1.jsonl (clean) and
data/training/candidates_adapted_same_prompt.jsonl (held back).
"""
from __future__ import annotations

import sys

from _common import ROOT, setup_logging

from threadmind.adaption_workflow import file_sha256
from threadmind.io import read_jsonl, write_jsonl

PATH = ROOT / "data/training/threadmind_train_v1.jsonl"


def main() -> int:
    setup_logging()
    rows, _ = read_jsonl(PATH)
    seed_prompts = {r["prompt"] for r in rows if r.get("origin") == "local_generator_v1"}
    held = [r for r in rows if r.get("origin") == "adaption_adapted" and r["prompt"] in seed_prompts]
    held_ids = {r["example_id"] for r in held}
    clean = [r for r in rows if r["example_id"] not in held_ids]
    write_jsonl(ROOT / "data/training/candidates_adapted_same_prompt.jsonl", held)
    write_jsonl(PATH, clean)
    print(f"clean rows: {len(clean)} (sha256 {file_sha256(PATH)[:16]}) | held back: {len(held)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
