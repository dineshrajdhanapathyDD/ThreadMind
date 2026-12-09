"""Build the Lambda deployment bundle for the public demo (local only; uploads nothing).

  python scripts/build_lambda_bundle.py            # trace, copy, install arm64 deps, verify, scan
  python scripts/build_lambda_bundle.py --no-deps  # skip pip (faster local checks)

Steps
 1. TRACE: run the API in public mode in a subprocess with an audit hook, call every public endpoint
    and record each project file it opens. This is the exact data the deployed app needs.
 2. FILTER: keep only traced files that pass the deny rules. Training-row files (train v1, seed, gen v2)
    are traced only for their sha256, so their hashes go to data/public_hashes.json and the rows stay out.
 3. COPY: backend package, the threadmind modules the backend imports, the allowed data files, and a
    root `lambda_entry.py` (handler `lambda_entry.handler`).
 4. DEPS: pip install pinned packages for Linux arm64, CPython 3.13, binary wheels only.
 5. VERIFY: copy only the project part of the bundle to a temp dir, run it in public mode against local
    dependencies, call every endpoint and require byte-identical JSON to the repo run.
 6. SCAN: forbidden artifacts and secrets (scripts/secret_scan.py) over the bundle's project files.
Writes build/lambda/ (git-ignored via build/) and reports/security/lambda_bundle_manifest.json.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build" / "lambda"
MANIFEST = ROOT / "reports" / "security" / "lambda_bundle_manifest.json"
PINNED = ["fastapi==0.139.2", "pydantic==2.12.5", "mangum==0.22.0", "jsonschema==4.24.1"]
CODE_DIRS = ["app/backend/threadmind_api"]
THREADMIND_MODULES = ["src/threadmind/__init__.py", "src/threadmind/constants.py", "src/threadmind/io.py",
                      "src/threadmind/schemas", "src/threadmind/validation/__init__.py",
                      "src/threadmind/validation/checks.py", "src/threadmind/evaluation"]
HASH_ONLY = {"data/training/threadmind_train_v1.jsonl", "data/synthetic/threadmind_research_100.jsonl",
             "data/synthetic/threadmind_gen_v0.2.jsonl"}
DENY = re.compile(r"(?i)(\.safetensors|\.tgz|\.tar\.gz|\.bin|\.gguf|\.zip)$|^\.env|kaggle\.json|^kaggle/|"
                  r"^data/(training|synthetic|raw|processed|review)/|^data/validation/.*\.jsonl$|"
                  r"^models/(?!checkpoints/[^/]+/(adapter_config|trainer_state)\.json$)|"
                  r"^reports/(adaption_|security/|eval/kaggle_download|eval/archive)|\.log$")
DEPS_DENY = re.compile(r"(?i)(^|/)(tests?|__pycache__)(/|$)|\.pyc$")

TRACE_SCRIPT = r'''
import json, os, sys
root = sys.argv[1]
opened = set()
def hook(event, args):
    if event == "open" and isinstance(args[0], str):
        p = os.path.abspath(args[0])
        if p.startswith(root) and os.path.isfile(p):
            opened.add(os.path.relpath(p, root).replace(os.sep, "/"))
sys.addaudithook(hook)
sys.path.insert(0, os.path.join(root, "app", "backend"))
from fastapi.testclient import TestClient
from threadmind_api.main import app
c = TestClient(app)
paths = ["/api/health", "/api/snapshot", "/api/evaluation/metrics", "/api/models", "/api/datasets", "/api/demo/examples",
         "/api/reports", "/api/datasets/bench_v1/rows?limit=5", "/api/datasets/train_v1/rows"]
paths += ["/api/demo/examples/" + e["example_id"] for e in c.get("/api/demo/examples").json()]
paths += ["/api/reports/" + d["key"] for d in c.get("/api/reports").json()]
responses = {}
for p in paths:
    r = c.get(p)
    responses[p] = [r.status_code, r.text]
rec = [{"id": "P00%d" % i, "text": "A synthetic record with enough text."} for i in (1, 2, 3)]
for p, body in (("/api/research/validate", {"records": rec}), ("/api/research/analyze", {"records": rec})):
    r = c.post(p, json=body)
    responses["POST " + p] = [r.status_code, r.text]
json.dump({"opened": sorted(opened), "responses": responses}, open(sys.argv[2], "w", encoding="utf-8"))
'''


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def run_trace(root: Path, env_extra: dict[str, str]) -> dict:
    with tempfile.TemporaryDirectory() as td:
        script, out = Path(td) / "trace.py", Path(td) / "trace.json"
        script.write_text(TRACE_SCRIPT, encoding="utf-8")
        env = {**os.environ, "THREADMIND_PUBLIC": "1", "ALLOWED_ORIGINS": "https://example.amplifyapp.com", **env_extra}
        env.pop("PYTHONPATH", None)
        subprocess.run([sys.executable, "-W", "ignore", str(script), str(root), str(out)], env=env, check=True, cwd=td)
        return json.loads(out.read_text(encoding="utf-8"))


def copy_file(rel: str, dest_root: Path) -> None:
    dst = dest_root / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / rel, dst)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-deps", action="store_true")
    a = ap.parse_args()

    print("1/6 trace public endpoints in the repo")
    ref = run_trace(ROOT, {})
    bad = {p: v[0] for p, v in ref["responses"].items() if v[0] >= 500 and "analyze" not in p}
    if bad:
        print("REFUSING: endpoints fail in public mode:", bad)
        return 1
    traced = [f for f in ref["opened"] if not f.startswith(("app/", "src/"))]

    print("2/6 filter")
    data_files = [f for f in traced if not DENY.search(f)]
    denied = sorted(set(traced) - set(data_files))
    unexpected = [f for f in denied if f not in HASH_ONLY]
    if unexpected:
        print("REFUSING: the app reads files that the deny rules exclude (would break in Lambda):", unexpected)
        return 1

    print("3/6 copy")
    if OUT.exists():
        shutil.rmtree(OUT, onexc=lambda fn, p, e: (os.chmod(p, 0o666), fn(p)))
    OUT.mkdir(parents=True)
    for d in CODE_DIRS:
        for p in (ROOT / d).glob("*.py"):
            copy_file(p.relative_to(ROOT).as_posix(), OUT)
    for m in THREADMIND_MODULES:
        p = ROOT / m
        files = [p] if p.is_file() else [x for x in p.rglob("*") if x.is_file() and "__pycache__" not in x.parts]
        for f in files:
            copy_file(f.relative_to(ROOT).as_posix(), OUT)
    for f in data_files:
        copy_file(f, OUT)
    hashes = {f: sha(ROOT / f) for f in sorted(HASH_ONLY & set(traced))}
    (OUT / "data").mkdir(exist_ok=True)
    (OUT / "data" / "public_hashes.json").write_text(json.dumps(hashes, indent=2), encoding="utf-8")
    (OUT / "lambda_entry.py").write_text(
        '"""Lambda handler: lambda_entry.handler (public demo)."""\n'
        "import os\nimport sys\n\n"
        "sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'app', 'backend'))\n\n"
        "from threadmind_api.lambda_handler import handler  # noqa: E402,F401\n", encoding="utf-8")
    build_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    (OUT / "BUILD_ID.txt").write_text(build_id + "\n", encoding="utf-8")   # new asset hash on every build
    project_files = sorted(p.relative_to(OUT).as_posix() for p in OUT.rglob("*") if p.is_file())

    print("4/6 dependencies (linux arm64, cp313, wheels only)")
    if not a.no_deps:
        subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--no-compile", "--target", str(OUT),
                        "--platform", "manylinux2014_aarch64", "--implementation", "cp", "--python-version", "3.13",
                        "--only-binary=:all:", "--upgrade", *PINNED], check=True)
        for p in sorted(OUT.rglob("*"), reverse=True):
            rel = p.relative_to(OUT).as_posix()
            if rel not in project_files and DEPS_DENY.search(rel):
                shutil.rmtree(p) if p.is_dir() else p.unlink()

    print("5/6 verify the bundle's project files in isolation")
    with tempfile.TemporaryDirectory() as td:
        iso = Path(td) / "bundle"
        for f in project_files:
            (iso / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(OUT / f, iso / f)
        got = run_trace(iso, {})
    diffs = [p for p in ref["responses"] if got["responses"].get(p) != ref["responses"][p]]
    if diffs:
        print("REFUSING: bundle responses differ from the repo:", diffs[:10])
        return 1

    print("6/6 scan")
    forbidden = [f for f in project_files if DENY.search(f) and f not in ("data/public_hashes.json",)]
    scan_dir = Path(tempfile.mkdtemp())
    for f in project_files:
        (scan_dir / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(OUT / f, scan_dir / f)
    scan = subprocess.run([sys.executable, str(ROOT / "scripts/secret_scan.py"), "--dir", str(scan_dir),
                           "--json", "reports/security/lambda_bundle_scan.json"], capture_output=True, text=True)
    shutil.rmtree(scan_dir, ignore_errors=True)
    scan_summary = json.loads((ROOT / "reports/security/lambda_bundle_scan.json").read_text(encoding="utf-8"))["summary"]
    all_files = [p for p in OUT.rglob("*") if p.is_file()]
    deps_forbidden = [p.relative_to(OUT).as_posix() for p in all_files
                      if re.search(r"(?i)\.(safetensors|gguf|pem|key)$|kaggle\.json|(^|/)\.env$", p.name)]
    manifest = {
        "built_at": build_id, "bundle_dir": "build/lambda", "handler": "lambda_entry.handler",
        "runtime": "python3.13", "architecture": "arm64", "pinned_dependencies": PINNED,
        "project_files": {f: sha(OUT / f) for f in project_files},
        "hash_only_not_packaged": hashes, "denied_files_traced": denied,
        "total_files": len(all_files), "total_bytes": sum(p.stat().st_size for p in all_files),
        "project_bytes": sum((OUT / f).stat().st_size for f in project_files),
        "isolated_responses_identical": not diffs, "endpoints_checked": len(ref["responses"]),
        "forbidden_project_files": forbidden, "forbidden_files_anywhere": deps_forbidden,
        "secret_scan": scan_summary,
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps({k: manifest[k] for k in ("total_files", "total_bytes", "project_bytes", "endpoints_checked",
                                               "isolated_responses_identical", "forbidden_project_files",
                                               "forbidden_files_anywhere", "secret_scan", "denied_files_traced")}, indent=1))
    ok = not diffs and not forbidden and not deps_forbidden and scan_summary["high"] == 0 and scan.returncode == 0
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
