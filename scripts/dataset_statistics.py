"""Distribution statistics for a ThreadMind JSONL dataset.

Usage:
    python scripts/dataset_statistics.py [path.jsonl] [--out reports/dataset_statistics.json]
"""
from __future__ import annotations

import argparse
import json
import logging
import statistics
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from threadmind.io import read_jsonl  # noqa: E402

log = logging.getLogger("dataset_statistics")


def _summary(values: list[float]) -> dict[str, float]:
    if not values:
        return {}
    return {"min": min(values), "max": max(values), "mean": round(statistics.mean(values), 2),
            "median": statistics.median(values)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("path", type=Path, nargs="?", default=ROOT / "data" / "synthetic" / "threadmind_research_100.jsonl")
    ap.add_argument("--out", type=Path, default=ROOT / "reports" / "dataset_statistics.json")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    rows, parse_errors = read_jsonl(args.path)
    cat, dom, topic, rel, status, conf, rtype, design = (Counter() for _ in range(8))
    n_records, n_claims, n_rels, prompt_chars, completion_chars = [], [], [], [], []
    cat_x_dom: Counter = Counter()
    unparsed = 0
    for row in rows:
        cat[row.get("category")] += 1
        dom[row.get("domain")] += 1
        topic[row.get("topic_key")] += 1
        cat_x_dom[f"{row.get('category')}|{row.get('domain')}"] += 1
        recs = row.get("records") or []
        n_records.append(len(recs))
        for r in recs:
            rtype[r.get("record_type")] += 1
            design[r.get("study_design")] += 1
        prompt_chars.append(len(row.get("prompt", "")))
        completion_chars.append(len(row.get("completion", "")))
        try:
            comp = json.loads(row["completion"])
        except (KeyError, TypeError, json.JSONDecodeError):
            unparsed += 1
            continue
        n_claims.append(len(comp.get("main_claims", [])))
        n_rels.append(len(comp.get("relationships", [])))
        for r in comp.get("relationships", []):
            rel[r.get("relationship")] += 1
        for c in comp.get("main_claims", []):
            status[c.get("evidence_status")] += 1
        conf[comp.get("overall_confidence")] += 1

    stats = {
        "dataset": str(args.path.relative_to(ROOT) if args.path.is_relative_to(ROOT) else args.path),
        "computed_at": datetime.now(timezone.utc).isoformat(),
        "rows": len(rows),
        "json_parse_errors": len(parse_errors),
        "unparseable_completions": unparsed,
        "category_distribution": dict(cat),
        "domain_distribution": dict(dom),
        "category_by_domain": dict(sorted(cat_x_dom.items())),
        "distinct_topics": len(topic),
        "rows_per_topic": _summary([float(v) for v in topic.values()]),
        "relationship_label_distribution": dict(rel),
        "evidence_status_distribution": dict(status),
        "overall_confidence_distribution": dict(conf),
        "record_type_distribution": dict(rtype),
        "study_design_distribution": dict(design),
        "records_per_example": _summary([float(x) for x in n_records]),
        "claims_per_example": _summary([float(x) for x in n_claims]),
        "relationships_per_example": _summary([float(x) for x in n_rels]),
        "prompt_chars": _summary([float(x) for x in prompt_chars]),
        "completion_chars": _summary([float(x) for x in completion_chars]),
        "approx_tokens_per_example": _summary([round((p + c) / 4) for p, c in zip(prompt_chars, completion_chars)]),
        "note": "approx_tokens uses 4 characters per token as a rough estimate, not a tokenizer count.",
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(stats, indent=2, ensure_ascii=False), encoding="utf-8")
    log.info("rows=%d categories=%s", len(rows), dict(cat))
    log.info("relationships=%s", dict(rel))
    log.info("evidence=%s", dict(status))
    log.info("wrote %s", args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
