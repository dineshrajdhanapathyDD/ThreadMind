"""Check that each prompt asks for the output format its completion uses (local, free).

A prompt that requests other keys (e.g. 'studies', 'links') paired with a completion in the
ThreadMind schema teaches the model to ignore instructions. Such rows are flagged.

  python scripts/check_prompt_format.py [path.jsonl]
Writes reports/prompt_format_check.json.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

from _common import ROOT, setup_logging, show

from threadmind.io import read_jsonl

KEYS = ("research_question", "main_claims", "relationships", "unresolved_questions", "overall_confidence")


def classify(prompt: str) -> str:
    hit = sum(k in prompt for k in KEYS)
    return "asks_for_threadmind_keys" if hit >= 4 else ("partial" if hit else "asks_other_format")


def main() -> int:
    setup_logging()
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data/processed/adapted_v0.1/threadmind_adapted_v0.1.valid.jsonl"
    rows, _ = read_jsonl(path)
    counts: Counter = Counter()
    other_keys: Counter = Counter()
    flagged = []
    for r in rows:
        c = classify(r["prompt"])
        counts[f"{r.get('origin')}|{c}"] += 1
        if c != "asks_for_threadmind_keys":
            flagged.append(r["example_id"])
            other_keys.update(re.findall(r"'([a-z_]{4,30})'", r["prompt"])[:8])
    out = {"file": str(path.relative_to(ROOT)), "rows": len(rows), "by_origin_and_format": dict(counts),
           "flagged_rows": len(flagged), "flagged_ids": flagged, "other_key_names_requested": other_keys.most_common(15)}
    (ROOT / "reports" / "prompt_format_check.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    show("prompt format check", {k: v for k, v in out.items() if k != "flagged_ids"})
    return 0


if __name__ == "__main__":
    sys.exit(main())
