"""Watch the existing AutoScientist run, then download and verify its artifact. Free calls only.

Never creates a run. Polls autoscientist.get every --interval seconds, appends each reading to
reports/training_progress.jsonl, and on a terminal state:
  * writes reports/training_run.json (final run record)
  * reads the credit balance
  * if succeeded and download_available: downloads the archive (scripts/download_checkpoint.py logic),
    then verifies the adapter without torch (adapter_config vs best_hyperparams, safetensors header)
    -> reports/checkpoint_verification.json

  python scripts/post_training.py [--interval 600] [--max-hours 8]
  python scripts/post_training.py --verify-only      # re-run checks on an already downloaded archive
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
import tarfile
import time
from collections import Counter
from pathlib import Path

from _common import ROOT, setup_logging, show

from threadmind.adaption_client import get_client
from threadmind.adaption_workflow import download_checkpoint, file_sha256, load_state, now, write_json

RUN_KEY = "threadmind-sft"
EXPECTED_BASE = "Qwen/Qwen3.5-4B"
BASE_ALIASES = {"togethercomputer/Qwen3.5-4B"}  # recorded 2026-12-07; see reports/adapter_base_compat.json


def safetensors_header(path: Path) -> dict:
    with path.open("rb") as fh:
        n = struct.unpack("<Q", fh.read(8))[0]
        return json.loads(fh.read(n))


def verify(run: dict, dest: Path) -> dict:
    files = sorted(str(p.relative_to(dest)).replace("\\", "/") for p in dest.rglob("*") if p.is_file())
    out: dict = {"checked_at": now(), "run_id": run["id"], "files": files, "problems": []}
    cfg_p = next(dest.rglob("adapter_config.json"), None)
    st_p = next(dest.rglob("adapter_model.safetensors"), None)
    full = [f for f in files if f.endswith(".safetensors") and "adapter_model" not in f]
    out["format"] = ("lora_adapter (requires base model Qwen/Qwen3.5-4B)" if cfg_p and st_p
                     else "full_weights" if full else "unknown")
    if cfg_p:
        cfg = json.loads(cfg_p.read_text(encoding="utf-8"))
        out["adapter_config"] = cfg
        bh = run.get("best_hyperparams") or {}
        base = cfg.get("base_model_name_or_path")
        out["base_model_name_or_path"] = base
        if base == EXPECTED_BASE:
            pass
        elif base in BASE_ALIASES:
            out.setdefault("warnings", []).append(
                f"adapter declares base {base!r} (training provider copy, not public); architecture checked against "
                f"{EXPECTED_BASE} in reports/adapter_base_compat.json; weight identity not proven")
        else:
            out["problems"].append(f"base_model_name_or_path is {base!r}, expected {EXPECTED_BASE!r}")
        if bh.get("lora_r") is not None and float(cfg.get("r", -1)) != float(bh["lora_r"]):
            out["problems"].append(f"r {cfg.get('r')} != best_hyperparams.lora_r {bh['lora_r']}")
        if bh.get("lora_alpha") is not None and float(cfg.get("lora_alpha", -1)) != float(bh["lora_alpha"]):
            out["problems"].append(f"lora_alpha {cfg.get('lora_alpha')} != {bh['lora_alpha']}")
        tm = cfg.get("target_modules")
        want = {x.strip() for x in str(bh.get("lora_trainable_modules", "")).split(",") if x.strip()}
        have = set(tm) if isinstance(tm, list) else ({tm} if isinstance(tm, str) else set())
        out["target_modules"] = sorted(have)
        if want and want != {"all-linear"} and have and want != have:
            out["problems"].append(f"target_modules {sorted(have)} != best_hyperparams {sorted(want)}")
        if str(cfg.get("peft_type", "")).upper() != "LORA":
            out["problems"].append(f"peft_type is {cfg.get('peft_type')!r}")
    if st_p:
        h = safetensors_header(st_p)
        tensors = {k: v for k, v in h.items() if k != "__metadata__"}
        out["adapter_safetensors"] = {"bytes": st_p.stat().st_size, "sha256": file_sha256(st_p),
                                      "tensors": len(tensors), "dtypes": dict(Counter(v["dtype"] for v in tensors.values())),
                                      "lora_A": sum("lora_A" in k for k in tensors), "lora_B": sum("lora_B" in k for k in tensors),
                                      "sample_names": sorted(tensors)[:6]}
        ranks = {v["shape"][0] for k, v in tensors.items() if "lora_A" in k}
        out["adapter_safetensors"]["lora_A_ranks"] = sorted(ranks)
        if out["adapter_safetensors"]["lora_A"] == 0 or out["adapter_safetensors"]["lora_A"] != out["adapter_safetensors"]["lora_B"]:
            out["problems"].append("lora_A / lora_B tensor counts are zero or unequal")
        if cfg_p and ranks and ranks != {int(out["adapter_config"].get("r", -1))}:
            out["problems"].append(f"lora_A ranks {sorted(ranks)} != config r")
    elif out["format"].startswith("lora"):
        out["problems"].append("adapter_model.safetensors missing")
    out["tokenizer_files"] = [f for f in files if "tokenizer" in f or f.endswith("vocab.json") or f.endswith("merges.txt")]
    out["passes_static_checks"] = not out["problems"] and out["format"] != "unknown"
    out["note"] = ("Static checks only. Loading on the base model and generating is verified in the evaluation "
                   "smoke stage (scripts/run_inference.py --stage smoke).")
    return out


def main() -> int:
    setup_logging()
    ap = argparse.ArgumentParser()
    ap.add_argument("--interval", type=int, default=600)
    ap.add_argument("--max-hours", type=float, default=8)
    ap.add_argument("--verify-only", action="store_true")
    a = ap.parse_args()
    run_id = load_state()["runs"][RUN_KEY]["run_id"]
    c = get_client()
    if a.verify_only:
        run = json.loads((ROOT / "reports/training_run.json").read_text(encoding="utf-8"))["run"]
        dest = ROOT / "models/checkpoints" / run_id
        res = verify(run, dest)
        arc = ROOT / "models/checkpoints" / f"{run_id}.tgz"
        res.update({"archive": str(arc.relative_to(ROOT)), "archive_sha256": file_sha256(arc), "archive_bytes": arc.stat().st_size,
                    "archive_format": "zstd-compressed tar (despite the .tgz name); extracted with tar --zstd in WSL"})
        write_json(ROOT / "reports/checkpoint_verification.json", res)
        show("checkpoint verification", {k: res[k] for k in ("format", "problems", "passes_static_checks")})
        return 0 if res["passes_static_checks"] else 1

    prog = ROOT / "reports/training_progress.jsonl"
    deadline = time.time() + a.max_hours * 3600
    last = None
    while True:
        try:
            d = c.autoscientist.get(run_id).to_dict()
        except Exception as exc:  # transient network errors: log and retry
            print(f"{now()} read failed: {type(exc).__name__}", flush=True)
            time.sleep(a.interval)
            continue
        snap = {k: d.get(k) for k in ("status", "iterations_completed", "best_win_rate", "download_available", "error")}
        if snap != last:
            with prog.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({"at": now(), **snap, "best_hyperparams": d.get("best_hyperparams")}) + "\n")
            print(f"{now()} {snap}", flush=True)
            last = snap
        if d["status"] in ("succeeded", "failed", "cancelled") or time.time() > deadline:
            break
        time.sleep(a.interval)

    write_json(ROOT / "reports/training_run.json", {"checked_at": now(), "run": d})
    try:
        r = c.datasets.invent(rows=10, estimate=True, name="threadmind-balance-check",
                              dataset_prompt="Balance check for ThreadMind scientific research reconstruction data.")
        with (ROOT / "reports/credit_ledger.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"at": now(), "label": f"after AutoScientist run {d['status']}",
                                 "available_credits": float(r.available_credits),
                                 "source": "datasets.invent(estimate=True).available_credits"}) + "\n")
    except Exception as exc:
        print(f"balance read failed: {type(exc).__name__}")
    if d["status"] != "succeeded":
        print(f"run ended as {d['status']}: {d.get('error')}")
        return 1
    if not d.get("download_available"):
        print("succeeded but download_available is false")
        return 1
    archive = ROOT / "models/checkpoints" / f"{run_id}.tgz"
    download_checkpoint(run_id, archive)
    dest = ROOT / "models/checkpoints" / run_id
    with tarfile.open(archive) as tf:
        tf.extractall(dest, filter="data")
    res = verify(d, dest)
    res.update({"archive": str(archive.relative_to(ROOT)), "archive_sha256": file_sha256(archive),
                "archive_bytes": archive.stat().st_size})
    write_json(ROOT / "reports/checkpoint_verification.json", res)
    show("checkpoint verification", {k: res[k] for k in ("format", "files", "problems", "passes_static_checks")})
    return 0 if res["passes_static_checks"] else 1


if __name__ == "__main__":
    sys.exit(main())
