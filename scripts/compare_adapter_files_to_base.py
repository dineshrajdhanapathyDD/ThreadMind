"""Compare the archive's tokenizer/config files with the public Qwen/Qwen3.5-4B repo, byte for byte (read-only).

Uses the Hugging Face tree API at the pinned revision: LFS files carry a sha256 (`lfs.oid`); small files
carry a git blob SHA-1 (`oid`), which is recomputed locally as sha1("blob <size>\\0" + bytes).
This is partial evidence about the provider copy; it says nothing about the base WEIGHTS.
Writes reports/adapter_files_vs_public_base.json.
"""
from __future__ import annotations

import hashlib
import json
import sys
import urllib.request

from _common import ROOT, show

from threadmind.adaption_workflow import now

RUN = "dc3d7dda-b817-4464-b462-9a21514cf09d"
D = ROOT / "models/checkpoints" / RUN
REV = "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"


def git_blob_sha1(b: bytes) -> str:
    return hashlib.sha1(b"blob %d\x00" % len(b) + b).hexdigest()


def main() -> int:
    tree = json.loads(urllib.request.urlopen(
        f"https://huggingface.co/api/models/Qwen/Qwen3.5-4B/tree/{REV}", timeout=30).read())
    pub = {t["path"]: t for t in tree if t.get("type") == "file"}
    rows = []
    for f in sorted(p.name for p in D.iterdir() if p.is_file()):
        b = (D / f).read_bytes()
        t = pub.get(f)
        if not t:
            rows.append({"file": f, "in_public_repo": False})
            continue
        if t.get("lfs"):
            same = hashlib.sha256(b).hexdigest() == t["lfs"]["oid"]
        else:
            same = git_blob_sha1(b) == t["oid"]
        rows.append({"file": f, "in_public_repo": True, "identical": same, "local_bytes": len(b), "public_bytes": t.get("size")})
    out = {"checked_at": now(), "public_repo": f"Qwen/Qwen3.5-4B@{REV}", "files": rows,
           "note": "Identical tokenizer/config files do not prove identical base weights."}
    (ROOT / "reports/adapter_files_vs_public_base.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    show("archive files vs public base repo", rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
