"""Download and inspect the best AutoScientist checkpoint (free download).

  python scripts/download_checkpoint.py [--run-key threadmind-sft]
Saves models/checkpoints/<run_id>.tgz, extracts it, and writes reports/checkpoint_manifest.json
stating whether the archive is a LoRA adapter or full weights, based on the files present.
"""
from __future__ import annotations

import argparse
import json
import sys
import tarfile

from _common import ROOT, setup_logging, show

from threadmind.adaption_workflow import download_checkpoint, file_sha256, load_state, now, write_json


def classify(names: list[str]) -> str:
    base = {n.split("/")[-1] for n in names}
    if {"adapter_config.json", "adapter_model.safetensors"} <= base:
        return "lora_adapter (requires the base model)"
    if any(n.endswith(".safetensors") for n in base) and "config.json" in base:
        return "full_weights"
    return "unknown (inspect manually)"


def main() -> int:
    setup_logging()
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-key", default="threadmind-sft")
    a = ap.parse_args()
    run_id = load_state()["runs"][a.run_key]["run_id"]
    archive = ROOT / "models" / "checkpoints" / f"{run_id}.tgz"
    download_checkpoint(run_id, archive)
    dest = archive.with_suffix("")
    with tarfile.open(archive) as tf:
        members = tf.getmembers()
        tf.extractall(dest, filter="data")
    names = [m.name for m in members if m.isfile()]
    manifest = {"run_id": run_id, "downloaded_at": now(), "archive": str(archive.relative_to(ROOT)),
                "archive_sha256": file_sha256(archive), "extracted_to": str(dest.relative_to(ROOT)),
                "files": sorted(names), "format": classify(names)}
    cfg = next((p for p in dest.rglob("adapter_config.json")), None)
    if cfg:
        manifest["adapter_config"] = json.loads(cfg.read_text(encoding="utf-8"))
    write_json(ROOT / "reports" / "checkpoint_manifest.json", manifest)
    show("checkpoint", {k: manifest[k] for k in ("run_id", "format", "files")})
    return 0


if __name__ == "__main__":
    sys.exit(main())
