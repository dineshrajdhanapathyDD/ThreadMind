"""Stage local folders for the Kaggle CLI (no network). Upload only after approval.

  python scripts/stage_kaggle_push.py [--user dineshrajdhanapathy]
Creates
  kaggle/push/dataset/  files from threadmind-eval-inputs + dataset-metadata.json (private by default)
  kaggle/push/kernel/   threadmind_eval_smoke.ipynb + kernel-metadata.json (private, GPU, internet)
Metadata fields follow the templates written by `kaggle datasets init` / `kaggle kernels init`
(Kaggle CLI 2.2.5, checked 2026-12-07).
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys

from _common import ROOT


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--user", default="dineshrajdhanapathy")
    a = ap.parse_args()
    src = ROOT / "kaggle/threadmind-eval-inputs"
    if (src / "adapter").exists():
        print("REFUSING: bundle contains an adapter; adapter upload needs separate approval")
        return 1
    push = ROOT / "kaggle/push"
    if push.exists():
        shutil.rmtree(push)
    ds, kn = push / "dataset", push / "kernel"
    shutil.copytree(src, ds)
    slug = "threadmind-eval-inputs"
    (ds / "dataset-metadata.json").write_text(json.dumps({
        "title": "ThreadMind eval inputs (private)", "id": f"{a.user}/{slug}",
        "licenses": [{"name": "other"}]}, indent=2), encoding="utf-8")
    kn.mkdir(parents=True)
    shutil.copy(ROOT / "kaggle/threadmind_eval_smoke.ipynb", kn / "threadmind_eval_smoke.ipynb")
    (kn / "kernel-metadata.json").write_text(json.dumps({
        "id": f"{a.user}/threadmind-eval-baseline-smoke", "title": "threadmind-eval-baseline-smoke",
        "code_file": "threadmind_eval_smoke.ipynb", "language": "python", "kernel_type": "notebook",
        "is_private": "true", "enable_gpu": "true", "enable_tpu": "false",
        "enable_internet": "true", "machine_shape": "",
        "dataset_sources": [f"{a.user}/{slug}"], "competition_sources": [], "kernel_sources": [], "model_sources": []},
        indent=2), encoding="utf-8")
    print(json.dumps({"dataset_folder": str(ds.relative_to(ROOT)), "kernel_folder": str(kn.relative_to(ROOT)),
                      "dataset_files": sorted(p.name for p in ds.iterdir())}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
