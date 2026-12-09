"""Check whether enhanced_* equals original_* in the raw-mode download (local)."""
import json
import sys

from _common import ROOT

from threadmind.io import read_jsonl

path = next((ROOT / "data/training/uploaded").glob("*.jsonl"))
rows, _ = read_jsonl(path)
res = {"rows": len(rows),
       "enhanced_prompt_equals_original": sum(r.get("enhanced_prompt") == r.get("original_prompt") for r in rows),
       "enhanced_completion_equals_original": sum(r.get("enhanced_completion") == r.get("original_completion") for r in rows),
       "enhanced_prompt_null": sum(r.get("enhanced_prompt") is None for r in rows),
       "enhanced_completion_null": sum(r.get("enhanced_completion") is None for r in rows)}
print(json.dumps(res, indent=2))
v = ROOT / "reports/train_v1_upload_verification.json"
d = json.loads(v.read_text(encoding="utf-8"))
d["enhanced_vs_original"] = res
v.write_text(json.dumps(d, indent=2), encoding="utf-8")
sys.exit(0)
