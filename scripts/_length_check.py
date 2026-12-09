"""Length of the uploaded training rows (local). Character counts are exact; tokens are estimated."""
import json
import sys

from _common import ROOT

from threadmind.io import read_jsonl

path = next((ROOT / "data/training/uploaded").glob("*.jsonl"))
rows, _ = read_jsonl(path)
tot = sorted(len(r["original_prompt"]) + len(r["original_completion"]) for r in rows)
out = {"rows": len(rows), "columns": sorted(rows[0].keys()),
       "non_empty_prompt": sum(bool(r["original_prompt"]) for r in rows),
       "non_empty_completion": sum(bool(r["original_completion"]) for r in rows),
       "completion_is_json": sum(1 for r in rows if json.loads(r["original_completion"])),
       "chars_prompt_plus_completion": {"min": tot[0], "median": tot[len(tot) // 2], "max": tot[-1]},
       "est_tokens_max_at_3_chars_per_token": round(tot[-1] / 3),
       "note": "Token estimate uses 3 chars/token (conservative). Exact count needs the Qwen tokenizer."}
print(json.dumps(out, indent=2))
(ROOT / "reports/train_v1_length_check.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
sys.exit(0)
