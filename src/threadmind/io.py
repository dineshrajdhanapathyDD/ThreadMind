"""JSONL helpers."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable


def write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            n += 1
    return n


def read_jsonl(path: Path) -> tuple[list[dict[str, Any]], list[tuple[int, str]]]:
    """Return (rows, parse_errors). parse_errors holds (line_number, message)."""
    rows: list[dict[str, Any]] = []
    errors: list[tuple[int, str]] = []
    with path.open(encoding="utf-8") as fh:
        for i, line in enumerate(fh, start=1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                errors.append((i, str(exc)))
                continue
            if not isinstance(obj, dict):
                errors.append((i, "line is not a JSON object"))
                continue
            rows.append(obj)
    return rows, errors
