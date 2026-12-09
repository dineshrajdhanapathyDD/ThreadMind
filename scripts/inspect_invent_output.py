"""Diagnose Invent output: JSON parse failures, schema gaps and real-world references.

  python scripts/inspect_invent_output.py [path]
Writes reports/invent_diagnosis.json. Read-only, local.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

from _common import ROOT, setup_logging, show

from threadmind.schemas import schema_errors

FENCE = "`" * 3
REAL_WORLD = ["PDBbind", "ImageNet", "CIFAR", "MNIST", "GLUE", "SQuAD", "COCO", "BERT", "ResNet", "GPT-",
              "et al", "doi", "arXiv", "http", "Nature", "Science (journal)"]


def main() -> int:
    setup_logging()
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else next((ROOT / "data" / "raw" / "invent").glob("*.jsonl"))
    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    starts, real, schema_err = Counter(), Counter(), Counter()
    fenced = recoverable = parsed = 0
    record_counts = Counter()
    for r in rows:
        prompt, comp = r.get("enhanced_prompt") or "", r.get("enhanced_completion") or ""
        record_counts[len(set(re.findall(r"\bP\d{3}\b", prompt)))] += 1
        text = prompt + comp
        for w in REAL_WORLD:
            if w.lower() in text.lower():
                real[w] += 1
        try:
            obj = json.loads(comp)
            parsed += 1
        except json.JSONDecodeError:
            starts[comp.strip()[:15]] += 1
            fenced += FENCE in comp
            m = re.search(r"\{.*\}", comp, re.S)
            obj = None
            if m:
                try:
                    obj = json.loads(m.group(0))
                    recoverable += 1
                except json.JSONDecodeError:
                    pass
        if isinstance(obj, dict):
            for e in schema_errors(obj):
                schema_err[re.sub(r"/\d+", "/N", e.split(":")[0])] += 1
    report = {"file": str(path.relative_to(ROOT)), "rows": len(rows), "columns": sorted(rows[0].keys()),
              "completion_parses_as_json": parsed, "non_json": len(rows) - parsed,
              "non_json_with_code_fence": fenced, "non_json_recoverable_by_extracting_object": recoverable,
              "non_json_start_patterns": starts.most_common(5),
              "schema_error_locations": schema_err.most_common(15),
              "distinct_record_ids_in_prompt": dict(sorted(record_counts.items())),
              "rows_mentioning_real_world_names": dict(real)}
    (ROOT / "reports" / "invent_diagnosis.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    show("Invent diagnosis", report)
    print("\nSample prompt (row 2, first 700 chars):\n" + (rows[1].get("enhanced_prompt") or "")[:700])
    return 0


if __name__ == "__main__":
    sys.exit(main())
