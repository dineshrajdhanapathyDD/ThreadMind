"""Secret and sensitive-content scanner (local, read-only).

  python scripts/secret_scan.py --git origin/main          # every file in a git tree (what GitHub serves)
  python scripts/secret_scan.py --dir app/frontend/dist    # a build or deployment bundle
  python scripts/secret_scan.py --dir build/lambda --json reports/x.json

Reports: credential patterns (AWS keys, private keys, tokens, API keys), credential-bearing
files, local filesystem paths, the AWS account ID, and forbidden artifacts (weights, archives,
validation rows). Secret VALUES are never printed: matches are shown as the first and last
2 characters with a length. Exit code 1 if any HIGH finding exists.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

HIGH = {
    "aws_access_key_id": re.compile(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b"),
    "aws_secret_assignment": re.compile(r"(?i)aws_?secret_?access_?key\s*[=:]\s*['\"]?([A-Za-z0-9/+=]{40})"),
    "private_key_block": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    "github_token": re.compile(r"\b(ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36}\b|github_pat_[A-Za-z0-9_]{60,}"),
    "hf_token": re.compile(r"\bhf_[A-Za-z0-9]{30,}\b"),
    "openai_style_key": re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    "slack_token": re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
    "kaggle_key_json": re.compile(r"\"key\"\s*:\s*\"[0-9a-f]{32}\""),
    "generic_secret_assignment": re.compile(
        # value must look like a credential: 12+ chars of key alphabet with both letters and digits
        # (excludes minified code such as React's `password:!0,email:!0,...` input-type table)
        r"(?i)\b(ADAPTION_API_KEY|KAGGLE_KEY|HF_TOKEN|HUGGINGFACE_TOKEN|API_KEY|SECRET_KEY|ACCESS_TOKEN|PASSWORD)\s*[=:]\s*['\"]?"
        r"((?=[A-Za-z0-9_\-/+=.]*[0-9])(?=[A-Za-z0-9_\-/+=.]*[A-Za-z])[A-Za-z0-9_\-/+=.]{12,})"),
    "bearer_token": re.compile(r"(?i)authorization\s*[:=]\s*['\"]?bearer\s+[A-Za-z0-9._-]{20,}"),
}
MEDIUM = {
    # Generic: an ARN with an account ID, or a 12-digit number written near the word "account".
    "aws_account_id": re.compile(r"arn:aws[a-z-]*:[a-z0-9-]+:[a-z0-9-]*:\d{12}:|(?i:account)\W{0,3}(?:(?i:id)\W{0,3})?[`'\"]?(?<![\d.])\d{12}(?![\d.])"),
    "windows_user_path": re.compile(r"(?i)\b[A-Z]:[\\/]+(?:Users|github work)[\\/]"),
    "wsl_mount_path": re.compile(r"/mnt/[a-z]/"),
}
# Project-specific identifiers are supplied at run time so they are never written into the repository:
#   THREADMIND_SCAN_ACCOUNT_IDS="111122223333,..."   THREADMIND_SCAN_IAM_USERS="user-a,user-b"
for _kind, _var in (("aws_account_id_exact", "THREADMIND_SCAN_ACCOUNT_IDS"), ("iam_user_name", "THREADMIND_SCAN_IAM_USERS")):
    _vals = [v.strip() for v in os.environ.get(_var, "").split(",") if v.strip()]
    if _vals:
        MEDIUM[_kind] = re.compile(r"\b(?:" + "|".join(re.escape(v) for v in _vals) + r")\b")
CREDENTIAL_FILES = re.compile(r"(?i)(^|/)(\.env(\..+)?|kaggle\.json|credentials(\.json)?|\.netrc|id_rsa|.*\.pem|.*\.key|.*\.p12|.*\.pfx|adaption_(probe|connection)\.json)$")
FORBIDDEN_ARTIFACTS = re.compile(r"(?i)(\.safetensors|\.tgz|\.tar\.gz|\.gguf|\.bin|\.pt|\.ckpt)$|(^|/)data/validation/.*\.jsonl$|(^|/)models/checkpoints/.*(model|tokenizer)")
PLACEHOLDER = re.compile(r"(?i)(your[_-]|example|placeholder|<|\$\{|xxx|\*\*\*|changeme|dummy|test[_-]?key)")
TEXT_EXT = {".py", ".ts", ".tsx", ".js", ".mjs", ".json", ".jsonl", ".md", ".txt", ".yaml", ".yml", ".toml", ".csv",
            ".html", ".css", ".sh", ".ps1", ".cfg", ".ini", ".env", ".example", ".jinja", ".svg", ".map", ""}


def mask(s: str) -> str:
    return f"{s[:2]}…{s[-2:]} (len {len(s)})" if len(s) > 6 else "***"


def scan_text(name: str, text: str) -> list[dict]:
    out = []
    for level, pats in (("HIGH", HIGH), ("MEDIUM", MEDIUM)):
        for kind, rx in pats.items():
            for m in rx.finditer(text):
                val = m.group(m.lastindex or 0)
                if level == "HIGH" and kind.startswith("generic") and PLACEHOLDER.search(val):
                    continue
                line = text.count("\n", 0, m.start()) + 1
                out.append({"level": level, "kind": kind, "file": name, "line": line,
                            "match": mask(val) if level == "HIGH" else val})
    return out


def iter_git(ref: str):
    names = subprocess.run(["git", "ls-tree", "-r", "--name-only", ref], cwd=ROOT, capture_output=True, text=True,
                           check=True).stdout.splitlines()
    for n in names:
        blob = subprocess.run(["git", "show", f"{ref}:{n}"], cwd=ROOT, capture_output=True, check=True).stdout
        yield n, blob


def iter_dir(d: Path):
    for p in sorted(d.rglob("*")):
        if p.is_file():
            yield p.relative_to(d).as_posix(), p.read_bytes()


def main() -> int:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--git")
    g.add_argument("--dir")
    ap.add_argument("--json")
    a = ap.parse_args()
    items = iter_git(a.git) if a.git else iter_dir((ROOT / a.dir).resolve())
    findings: list[dict] = []
    files = 0
    total = 0
    for name, blob in items:
        files += 1
        total += len(blob)
        if CREDENTIAL_FILES.search(name) and not name.endswith(".env.example"):
            findings.append({"level": "HIGH", "kind": "credential_file", "file": name, "line": 0, "match": name})
        if FORBIDDEN_ARTIFACTS.search(name):
            findings.append({"level": "HIGH", "kind": "forbidden_artifact", "file": name, "line": 0, "match": f"{len(blob)} bytes"})
        if Path(name).suffix.lower() in TEXT_EXT or blob[:1] in (b"{", b"["):
            try:
                findings += scan_text(name, blob.decode("utf-8"))
            except UnicodeDecodeError:
                pass
    summary = {"target": a.git or a.dir, "files": files, "bytes": total,
               "high": sum(f["level"] == "HIGH" for f in findings), "medium": sum(f["level"] == "MEDIUM" for f in findings),
               "by_kind": {k: sum(f["kind"] == k for f in findings) for k in sorted({f["kind"] for f in findings})}}
    if a.json:
        (ROOT / a.json).write_text(json.dumps({"summary": summary, "findings": findings}, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=1))
    for f in findings:
        if f["level"] == "HIGH":
            print("HIGH", f["kind"], f["file"], f["line"], f["match"])
    return 1 if summary["high"] else 0


if __name__ == "__main__":
    sys.exit(main())
