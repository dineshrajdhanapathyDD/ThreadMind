"""Generate the synthetic ThreadMind-Research-100 seed dataset (deterministic).

Usage:
    python scripts/generate_dataset.py [--seed 20261207] [--out data/synthetic/threadmind_research_100.jsonl]
"""
from __future__ import annotations

import argparse
import hashlib
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from threadmind.dataset.generator import DATASET_VERSION, generate_seed  # noqa: E402
from threadmind.io import write_jsonl  # noqa: E402

log = logging.getLogger("generate_dataset")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=20261207)
    ap.add_argument("--per-category", type=int, default=20)
    ap.add_argument("--out", type=Path, default=ROOT / "data" / "synthetic" / "threadmind_research_100.jsonl")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    rows = generate_seed(seed=args.seed, per_category=args.per_category)
    n = write_jsonl(args.out, rows)
    digest = hashlib.sha256(args.out.read_bytes()).hexdigest()
    log.info("wrote %d rows to %s (version %s, seed %d, sha256 %s)", n, args.out, DATASET_VERSION, args.seed, digest[:16])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
