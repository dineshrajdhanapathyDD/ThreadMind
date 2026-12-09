"""Stage the two PRIVATE 20-example ('short' stage) kernels from the verified smoke kernels (local only).

The notebooks are the smoke notebooks with the stage name changed from 'smoke' to 'short' (same script,
same datasets, same config). Checks the 20 IDs are balanced 4 per category before writing anything.
  python scripts/stage_short_kernels.py
"""
from __future__ import annotations

import importlib.util
import json
import shutil
import sys
from collections import Counter

from _common import ROOT

USER = "dineshrajdhanapathy"
PAIRS = [("kernel", "kernel_short", "threadmind-eval-baseline-short", "--label baseline"),
         ("kernel_tm", "kernel_tm_short", "threadmind-eval-threadmind-short", "--label threadmind")]


def main() -> int:
    spec = importlib.util.spec_from_file_location("ri", ROOT / "scripts/run_inference.py")
    ri = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ri)
    rows = [json.loads(x) for x in (ROOT / "data/benchmarks/threadmind_bench_v1.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    sel = ri.select_stage(rows, 20)
    cats = Counter(r["category"] for r in sel)
    by_id = {r["example_id"]: r["category"] for r in rows}
    assert len(sel) == 20 and set(cats.values()) == {4} and len(cats) == 5, cats
    assert all(by_id[r["example_id"]] == r["category"] for r in sel)
    assert len({r["example_id"] for r in sel}) == 20
    for src, dst, kid, label in PAIRS:
        s, d = ROOT / "kaggle/push" / src, ROOT / "kaggle/push" / dst
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True)
        meta = json.loads((s / "kernel-metadata.json").read_text(encoding="utf-8"))
        nb_name = meta["code_file"]
        nb = json.loads((s / nb_name).read_text(encoding="utf-8"))
        for c in nb["cells"]:
            c["source"] = [line.replace("smoke", "short").replace("SMOKE", "SHORT").replace("(5 examples", "(20 examples")
                           for line in c["source"]]
        code = "\n".join("".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code")
        assert "--stage short" in code and label in code and "--stage full" not in code and "--stage smoke" not in code
        new_nb = nb_name.replace("smoke", "short")
        (d / new_nb).write_text(json.dumps(nb, indent=1), encoding="utf-8")
        meta.update({"id": f"{USER}/{kid}", "title": kid, "code_file": new_nb})
        assert meta["is_private"] == "true"
        (d / "kernel-metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    out = {"short_ids": [r["example_id"] for r in sel], "per_category": dict(cats),
           "kernels": [p[2] for p in PAIRS]}
    (ROOT / "reports/eval/short_stage_ids.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
