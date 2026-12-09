"""Guards that keep held-out evaluation data out of training and uploads.

Any script that writes a training file or uploads rows to Adaption must call
`assert_trainable(rows, context)` (and `assert_trainable_path(path)` for file uploads).
A row is rejected if it is marked as validation/benchmark data, or if its prompt or
completion is byte-identical to a row of the frozen validation set or benchmark v1.
"""
from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parents[3]
VALIDATION_DIR = ROOT / "data" / "validation"
HELD_OUT_FILES = (VALIDATION_DIR / "threadmind_val_v1.jsonl", ROOT / "data" / "benchmarks" / "threadmind_bench_v1.jsonl")
HELD_OUT_PREFIXES = ("TM-VAL-", "TM-BENCH-")
HELD_OUT_VERSIONS = ("threadmind-val-", "threadmind-bench-")


class HeldOutDataError(RuntimeError):
    """Raised when held-out evaluation data would enter training or an upload."""


def _h(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


@lru_cache(maxsize=1)
def held_out_hashes() -> frozenset[str]:
    out: set[str] = set()
    for f in HELD_OUT_FILES:
        if f.exists():
            for line in f.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    r = json.loads(line)
                    out.add(_h(r["prompt"]))
                    out.add(_h(r["completion"] if isinstance(r["completion"], str) else json.dumps(r["completion"])))
    return frozenset(out)


def held_out_reason(row: dict[str, Any]) -> str | None:
    eid = str(row.get("example_id", ""))
    if eid.startswith(HELD_OUT_PREFIXES):
        return f"example_id {eid} is a held-out ID"
    if str(row.get("dataset_version", "")).startswith(HELD_OUT_VERSIONS):
        return f"dataset_version {row.get('dataset_version')} is held out"
    if row.get("split") in ("validation", "benchmark") or row.get("do_not_train"):
        return f"row marked split={row.get('split')} do_not_train={row.get('do_not_train')}"
    hashes = held_out_hashes()
    for key in ("prompt", "completion"):
        v = row.get(key)
        if isinstance(v, str) and _h(v) in hashes:
            return f"{key} is identical to a held-out row"
    return None


def assert_trainable(rows: Iterable[dict[str, Any]], context: str) -> None:
    bad = [(i, r) for i, r in enumerate(rows) if held_out_reason(r)]
    if bad:
        i, r = bad[0]
        raise HeldOutDataError(f"{context}: {len(bad)} held-out row(s) found; first at index {i}: {held_out_reason(r)}")


def assert_trainable_path(path: Path | str) -> None:
    p = Path(path).resolve()
    if VALIDATION_DIR.resolve() in p.parents or p in {f.resolve() for f in HELD_OUT_FILES}:
        raise HeldOutDataError(f"{p} is held-out evaluation data and must not be used for training or upload")
