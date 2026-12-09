"""Paths to existing project artifacts. The API only READS these files."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

REPORTS = ROOT / "reports"
EVAL = REPORTS / "eval"
DATA = ROOT / "data"
DOCS = ROOT / "docs"
RUN_ID = "dc3d7dda-b817-4464-b462-9a21514cf09d"
CHECKPOINT = ROOT / "models" / "checkpoints" / RUN_ID

DATASET_FILES = {
    "train_v1": DATA / "training" / "threadmind_train_v1.jsonl",
    "bench_v1": DATA / "benchmarks" / "threadmind_bench_v1.jsonl",
    "seed_v0_1": DATA / "synthetic" / "threadmind_research_100.jsonl",
    "gen_v0_2": DATA / "synthetic" / "threadmind_gen_v0.2.jsonl",
}


def read_json(path: Path, default: Any = None) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
