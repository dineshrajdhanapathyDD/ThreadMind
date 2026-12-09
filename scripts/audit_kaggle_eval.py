"""Read-only audit of the Kaggle evaluation inputs (local). Writes reports/kaggle_eval_audit.json.

  python scripts/audit_kaggle_eval.py
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import zipfile

import yaml
from _common import ROOT, show

from threadmind.adaption_workflow import file_sha256, now

ZIP = ROOT / "kaggle/threadmind-eval-inputs.zip"
NB = ROOT / "kaggle/threadmind_eval_smoke.ipynb"
SECRET_PATTERNS = [r"ADAPTION_API_KEY\s*=\s*\S", r"\"key\"\s*:\s*\"[0-9a-f]{20,}", r"hf_[A-Za-z0-9]{20,}",
                   r"KAGGLE_KEY\s*=\s*\S", r"sk-[A-Za-z0-9]{20,}", r"AKIA[0-9A-Z]{16}", r"aws_secret_access_key"]
BAD_NAMES = (".env", "kaggle.json", "credentials.json", "access_token", "adaption_state.json", "adaption_connection.json")


def h(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def main() -> int:
    res: dict = {"audited_at": now(), "checks": {}}
    c = res["checks"]

    def check(name: str, ok: bool, detail=None) -> None:
        c[name] = {"pass": bool(ok), "detail": detail}

    paths = {"zip": ZIP, "notebook": NB, "evaluation_kaggle.yaml": ROOT / "config/evaluation_kaggle.yaml",
             "evaluation.yaml": ROOT / "config/evaluation.yaml", "run_inference.py": ROOT / "scripts/run_inference.py",
             "benchmark": ROOT / "data/benchmarks/threadmind_bench_v1.jsonl",
             "evaluate_model.py": ROOT / "scripts/evaluate_model.py", "compare_baseline.py": ROOT / "scripts/compare_baseline.py",
             "metrics.py": ROOT / "src/threadmind/evaluation/metrics.py",
             "ingest_kaggle_outputs.py": ROOT / "scripts/ingest_kaggle_outputs.py"}
    check("files_exist_and_readable", all(p.is_file() and p.read_bytes() is not None for p in paths.values()),
          {k: p.is_file() for k, p in paths.items()})

    with zipfile.ZipFile(ZIP) as zf:
        names = sorted(zf.namelist())
        blobs = {n: zf.read(n) for n in names}
    res["zip"] = {"file": str(ZIP.relative_to(ROOT)), "sha256": file_sha256(ZIP), "bytes": ZIP.stat().st_size, "entries": names}
    expected = {"MANIFEST.json", "evaluation_kaggle.yaml", "run_inference.py", "threadmind_bench_v1.jsonl"}
    check("zip_contents_expected", set(names) == expected, {"missing": sorted(expected - set(names)),
                                                             "unexpected": sorted(set(names) - expected)})
    manifest = json.loads(blobs["MANIFEST.json"])
    mm = {n: manifest["files"].get(n) == h(blobs[n]) for n in manifest["files"]}
    check("manifest_sha256_matches_zip_entries", all(mm.values()), mm)
    src = {"evaluation_kaggle.yaml": paths["evaluation_kaggle.yaml"], "run_inference.py": paths["run_inference.py"],
           "threadmind_bench_v1.jsonl": paths["benchmark"]}
    same = {n: h(blobs[n]) == file_sha256(p) for n, p in src.items()}
    check("zip_entries_match_current_project_files", all(same.values()), same)
    check("zip_has_no_adapter", manifest.get("adapter") is None and not any("adapter" in n for n in names))
    hits = {}
    for n, b in blobs.items():
        t = b.decode("utf-8", "replace")
        found = [p for p in SECRET_PATTERNS if re.search(p, t)]
        if found:
            hits[n] = found
    bad = [n for n in names if n.split("/")[-1] in BAD_NAMES]
    check("no_secrets_or_credential_files_in_zip", not hits and not bad, {"pattern_hits": hits, "bad_names": bad})
    train_marker = any(b'"origin": "local_generator_v2"' in b or b"TM-G2-" in b for b in blobs.values())
    check("no_training_data_in_zip", not train_marker)

    kcfg = yaml.safe_load(paths["evaluation_kaggle.yaml"].read_text(encoding="utf-8"))
    acfg = yaml.safe_load(paths["evaluation.yaml"].read_text(encoding="utf-8"))
    diffs = []

    def walk(a, b, path=""):
        if isinstance(a, dict) and isinstance(b, dict):
            for k in set(a) | set(b):
                walk(a.get(k), b.get(k), f"{path}.{k}" if path else k)
        elif a != b:
            diffs.append({"key": path, "kaggle": a, "aws": b})
    walk(kcfg, acfg)
    check("kaggle_config_differs_from_aws_only_in_dtype", [d["key"] for d in diffs] == ["model.dtype"], diffs)
    check("benchmark_sha_matches_config", file_sha256(paths["benchmark"]) == kcfg["benchmark"]["expected_sha256"])
    rows = [json.loads(x) for x in paths["benchmark"].read_text(encoding="utf-8").splitlines() if x.strip()]
    check("benchmark_200_rows_40_per_category", len(rows) == 200 and all(
        sum(r["category"] == cat for r in rows) == 40 for cat in {r["category"] for r in rows}))
    ov = json.loads((ROOT / "reports/benchmark_overlap_vs_uploaded.json").read_text(encoding="utf-8"))
    check("benchmark_separate_from_uploaded_training_data", ov.get("no_overlap") is True,
          {k: ov[k] for k in ("identical_prompts", "identical_completions", "max_record_3gram_jaccard")})

    nb = json.loads(NB.read_text(encoding="utf-8"))
    code = "\n".join("".join(cl["source"]) for cl in nb["cells"] if cl["cell_type"] == "code")
    nb_files = re.findall(r"'(data/benchmarks/[^']+|config/[^']+|scripts/[^']+)'", code)
    check("notebook_paths_match_zip_files", {f.split("/")[-1] for f in nb_files} <= set(names),
          sorted(set(nb_files)))
    check("notebook_uses_kaggle_config", "--config config/evaluation_kaggle.yaml" in code)
    check("notebook_is_baseline_only", "--label threadmind" not in code and "--label baseline" in code)
    check("notebook_uses_smoke_stage_only", "--stage smoke" in code and "--stage short" not in code and "--stage full" not in code)
    res["identical_settings_note"] = ("Baseline and ThreadMind both run run_inference.py with the same YAML; only "
                                      "--adapter-dir differs. compare_baseline.py refuses runs whose recorded configs differ.")
    res["all_pass"] = all(v["pass"] for v in c.values())
    (ROOT / "reports/kaggle_eval_audit.json").write_text(json.dumps(res, indent=2, default=str), encoding="utf-8")
    show("audit", {k: v["pass"] for k, v in c.items()})
    for k, v in c.items():
        if not v["pass"]:
            print("FAIL", k, json.dumps(v["detail"], default=str)[:600])
    return 0 if res["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
