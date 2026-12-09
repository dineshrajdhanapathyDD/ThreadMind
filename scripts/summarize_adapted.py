"""Break down adapted-dataset validation by row origin (local, free).

  python scripts/summarize_adapted.py
Writes reports/adapted_breakdown.json.
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict

from _common import ROOT, setup_logging, show

from threadmind.io import read_jsonl
from threadmind.validation.checks import check_row


def main() -> int:
    setup_logging()
    rows, _ = read_jsonl(ROOT / "data" / "processed" / "adapted_v0.1" / "threadmind_adapted_v0.1.jsonl")
    by: dict[str, Counter] = defaultdict(Counter)
    total, ok, rej = Counter(), Counter(), Counter()
    rels, stats, recs = Counter(), Counter(), Counter()
    for r in rows:
        o = r.get("origin", "?")
        total[o] += 1
        if r.get("normalization_rejection"):
            rej[r["normalization_rejection"].split(":")[0]] += 1
        errs = [i for i in check_row(r)[0] if i.level == "error"]
        if not errs:
            ok[o] += 1
            rels.update(r.get("relationship_labels", []))
            stats.update(r.get("evidence_statuses", []))
            recs[len(r.get("records", []))] += 1
        for code in {i.code for i in errs}:
            by[o][code] += 1
    out = {"rows_by_origin": dict(total), "passing_by_origin": dict(ok),
           "expand_normalization_rejections": rej.most_common(),
           "error_rows_by_origin_and_code": {o: c.most_common() for o, c in by.items()},
           "passing_rows_relationship_label_presence": dict(rels), "passing_rows_status_presence": dict(stats),
           "passing_rows_records_per_example": dict(sorted(recs.items()))}
    (ROOT / "reports" / "adapted_breakdown.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    show("adapted breakdown", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
