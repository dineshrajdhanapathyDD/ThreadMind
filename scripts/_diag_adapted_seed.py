"""One-off diagnosis: how Adaptive Data changed the 100 seed completions."""
import json
import sys

from _common import ROOT

from threadmind.dataset.invent_normalize import normalize_completion
from threadmind.io import read_jsonl

rows, _ = read_jsonl(ROOT / "data/processed/adapted_v0.1/threadmind_adapted_v0.1.jsonl")
seed = {r["example_id"]: r for r in read_jsonl(ROOT / "data/synthetic/threadmind_research_100.jsonl")[0]}
fenced = unrecoverable = 0
claims_delta, rel_delta, len_ratio = [], [], []
for r in rows:
    if r.get("origin") != "adaption_adapted":
        continue
    c = r["completion"]
    try:
        new = json.loads(c)
    except json.JSONDecodeError:
        obj, log, reason = normalize_completion(c)
        fenced += "stripped code fence" in log
        unrecoverable += obj is None
        if obj is None:
            continue
        new = obj
    old = json.loads(seed[r["seed_example_id"]]["completion"])
    claims_delta.append(len(new.get("main_claims", [])) - len(old["main_claims"]))
    rel_delta.append(len(new.get("relationships", [])) - len(old["relationships"]))
    len_ratio.append(len(json.dumps(new)) / len(json.dumps(old)))
out = {"invalid_json_rows_with_code_fence": fenced, "invalid_json_unrecoverable": unrecoverable,
       "mean_claim_count_change": round(sum(claims_delta) / len(claims_delta), 2),
       "mean_relationship_count_change": round(sum(rel_delta) / len(rel_delta), 2),
       "mean_completion_length_ratio_new_over_old": round(sum(len_ratio) / len(len_ratio), 2)}
print(json.dumps(out, indent=2))
(ROOT / "reports" / "adapted_seed_diff.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
sys.exit(0)
