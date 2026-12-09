"""Diversity and similarity analysis of a training file (local).

  python scripts/diversity_report.py [path] [--show N]
Reports nearest-neighbour 3-gram Jaccard of record bodies, distinct record-text openings and
distinct completion explanation sentences. Writes reports/diversity_report.json.
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from collections import Counter
from pathlib import Path

from _common import ROOT, setup_logging, show

from threadmind.io import read_jsonl


def sh(t: str) -> set:
    w = re.findall(r"[a-z0-9]+", t.lower())
    return {tuple(w[i:i + 3]) for i in range(max(0, len(w) - 2))}


def main() -> int:
    setup_logging()
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?", default=str(ROOT / "data/training/threadmind_train_v1.jsonl"))
    ap.add_argument("--show", default="", help="comma-separated scenario variants to print one example of")
    a = ap.parse_args()
    rows, _ = read_jsonl(Path(a.path))
    S = [sh(r["prompt"].split("Research records:", 1)[-1]) for r in rows]
    nn = []
    for i, si in enumerate(S):
        best = 0.0
        for j, sj in enumerate(S):
            if i != j and si and sj:
                best = max(best, len(si & sj) / len(si | sj))
        nn.append(best)
    openings = Counter(" ".join(rec["text"].split()[:4]) for r in rows for rec in r["records"])
    expl = Counter(re.sub(r"P\d{3}", "P", e["explanation"].split(",")[0])[:60]
                   for r in rows for e in json.loads(r["completion"])["relationships"])
    out = {"rows": len(rows),
           "nearest_neighbour_jaccard": {"mean": round(statistics.mean(nn), 3), "median": round(statistics.median(nn), 3),
                                         "p95": round(sorted(nn)[int(0.95 * len(nn))], 3), "max": round(max(nn), 3)},
           "distinct_record_openings_4_words": len(openings), "top_record_openings": openings.most_common(8),
           "distinct_explanation_openings": len(expl)}
    (ROOT / "reports/diversity_report.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    show("diversity", out)
    for v in [x for x in a.show.split(",") if x]:
        r = next((r for r in rows if r.get("scenario_variant") == v), None)
        if r:
            print(f"\n===== {v} {r['example_id']} ({r['domain']})")
            print(r["prompt"].split("Research records:", 1)[-1].strip())
            c = json.loads(r["completion"])
            print("CLAIMS:", json.dumps([(x["claim"], x["source_ids"], x["evidence_status"]) for x in c["main_claims"]], ensure_ascii=False))
            print("RELS:", [(x["source_id"], x["relationship"], x["target_id"]) for x in c["relationships"]])
            print("CONTRA:", [x["source_ids"] for x in c["contradictions"]], "CONF:", c["overall_confidence"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
