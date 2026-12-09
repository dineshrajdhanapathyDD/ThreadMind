"""Generate benchmark outputs with the base model or base + ThreadMind LoRA adapter.

Runs on a GPU machine (planned: SageMaker training job on ml.g6.2xlarge, or a Kaggle GPU notebook).
Requires: torch, transformers, peft (not installed on the local PC). Settings come only from
config/evaluation.yaml so baseline and ThreadMind use identical conditions.

  python scripts/run_inference.py --label baseline  --stage smoke
  python scripts/run_inference.py --label threadmind --adapter-dir models/checkpoints/<run_id> --stage smoke
  ... --stage short, then --stage full

Writes reports/eval/<label>_<stage>_outputs.jsonl and reports/eval/<label>_<stage>_meta.json.
UNVERIFIED until the smoke stage passes: the model class used to load Qwen/Qwen3.5-4B
(architecture Qwen3_5ForConditionalGeneration) and the adapter's module names.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def select_stage(rows: list[dict], n: int) -> list[dict]:
    """Deterministic, category-balanced subset: the first n/k rows of each category in file order.

    n == len(rows) returns the full benchmark unchanged. Same benchmark file -> same IDs for every model.
    """
    if n >= len(rows):
        return rows
    cats: list[str] = []
    for r in rows:
        if r["category"] not in cats:
            cats.append(r["category"])
    if n % len(cats):
        raise ValueError(f"stage size {n} is not a multiple of {len(cats)} categories")
    per = n // len(cats)
    taken = {c: 0 for c in cats}
    out = []
    for r in rows:
        if taken[r["category"]] < per:
            out.append(r)
            taken[r["category"]] += 1
    return out


def load_model(cfg: dict, adapter_dir: str | None):
    import torch
    import transformers

    name, rev = cfg["model"]["base_model"], cfg["model"]["revision"]
    dtype = getattr(torch, cfg["model"]["dtype"])
    tok = transformers.AutoTokenizer.from_pretrained(name, revision=rev)
    model, used, errs = None, None, []
    # The ThreadMind adapter targets model.language_model.layers.* (Qwen3_5ForConditionalGeneration layout),
    # so both baseline and ThreadMind load the same full class first; the causal-LM class is a fallback only.
    for cls_name in cfg["model"].get("load_classes", ["AutoModelForImageTextToText", "AutoModelForCausalLM"]):
        cls = getattr(transformers, cls_name, None)
        if cls is None:
            continue
        try:
            # one GPU only, so both models run on identical hardware (Kaggle offers 2 x T4)
            model = cls.from_pretrained(name, revision=rev, torch_dtype=dtype,
                                        device_map={"": 0} if torch.cuda.is_available() else None)
            used = cls_name
            break
        except Exception as exc:  # record and try the next documented auto class
            errs.append(f"{cls_name}: {type(exc).__name__}: {str(exc)[:200]}")
    if model is None:
        raise RuntimeError("could not load base model: " + " | ".join(errs))
    if adapter_dir:
        from peft import PeftModel

        acfg = json.loads((Path(adapter_dir) / "adapter_config.json").read_text(encoding="utf-8"))
        declared = acfg.get("base_model_name_or_path")
        if declared != name and declared not in cfg["model"].get("adapter_base_aliases", []):
            raise RuntimeError(f"adapter base_model_name_or_path {declared!r} is neither {name!r} nor a recorded alias")
        if declared != name:
            errs.append(f"adapter declares base {declared!r}; loaded on {name}@{rev} (recorded alias)")
        model = PeftModel.from_pretrained(model, adapter_dir)
        injected = sum(1 for n, _ in model.named_modules() if n.endswith("lora_A"))
        if injected == 0:
            raise RuntimeError("adapter loaded but no LoRA modules were injected (module names do not match the base)")
        errs.append(f"lora_modules_injected={injected}")
    model.eval()
    return tok, model, used, errs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True, choices=["baseline", "threadmind"])
    ap.add_argument("--adapter-dir", default=None)
    ap.add_argument("--stage", default="smoke", choices=["smoke", "short", "full"])
    ap.add_argument("--config", default=str(ROOT / "config/evaluation.yaml"))
    a = ap.parse_args()
    if (a.label == "threadmind") != bool(a.adapter_dir):
        print("threadmind needs --adapter-dir; baseline must not have one")
        return 2
    cfg = yaml.safe_load(Path(a.config).read_text(encoding="utf-8"))
    bench = ROOT / cfg["benchmark"]["file"]
    if sha256(bench) != cfg["benchmark"]["expected_sha256"]:
        print("benchmark file does not match the pinned sha256")
        return 2
    rows = [json.loads(x) for x in bench.read_text(encoding="utf-8").splitlines() if x.strip()]
    rows = select_stage(rows, cfg["stages"][a.stage])

    import torch

    torch.manual_seed(cfg["generation"]["seed"])
    t_load = time.time()
    tok, model, used, load_errs = load_model(cfg, a.adapter_dir)
    load_seconds = round(time.time() - t_load, 1)
    mem_after_load = round(torch.cuda.memory_allocated() / 2**30, 2) if torch.cuda.is_available() else None
    gpu = {}
    if torch.cuda.is_available():
        p = torch.cuda.get_device_properties(0)
        gpu = {"name": p.name, "total_memory_gib": round(p.total_memory / 2**30, 2), "count": torch.cuda.device_count(),
               "capability": f"{p.major}.{p.minor}"}
    gen = cfg["generation"]
    out_dir = ROOT / "reports/eval"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{a.label}_{a.stage}_outputs.jsonl"
    t0 = time.time()
    with out_path.open("w", encoding="utf-8") as fh:
        for r in rows:
            msgs = ([{"role": "system", "content": cfg["prompting"]["system_prompt"]}] if cfg["prompting"]["system_prompt"] else [])
            msgs.append({"role": "user", "content": r["prompt"]})
            text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True,
                                           **cfg["prompting"]["chat_template_kwargs"])
            enc = tok(text, return_tensors="pt").to(model.device)
            if torch.cuda.is_available():
                torch.cuda.reset_peak_memory_stats()
            s = time.time()
            with torch.no_grad():
                ids = model.generate(**enc, do_sample=gen["do_sample"], max_new_tokens=gen["max_new_tokens"],
                                     repetition_penalty=gen["repetition_penalty"], pad_token_id=tok.pad_token_id)
            secs = time.time() - s
            new = ids[0, enc["input_ids"].shape[1]:]
            peak = round(torch.cuda.max_memory_allocated() / 2**30, 2) if torch.cuda.is_available() else None
            fh.write(json.dumps({"example_id": r["example_id"], "output": tok.decode(new, skip_special_tokens=True),
                                 "prompt_tokens": int(enc["input_ids"].shape[1]), "output_tokens": int(new.shape[0]),
                                 "hit_max_tokens": int(new.shape[0]) >= gen["max_new_tokens"],
                                 "seconds": round(secs, 2), "tokens_per_second": round(int(new.shape[0]) / secs, 2) if secs else None,
                                 "peak_gpu_memory_gib": peak}, ensure_ascii=False) + "\n")
            fh.flush()
    meta = {"label": a.label, "stage": a.stage, "rows": len(rows), "example_ids": [r["example_id"] for r in rows],
            "categories": {c: sum(r["category"] == c for r in rows) for c in sorted({r["category"] for r in rows})},
            "run_inference_sha256": sha256(Path(__file__)), "config": cfg, "model_class": used,
            "model_load_fallback_errors": load_errs, "adapter_dir": a.adapter_dir,
            "adapter_sha256": sha256(Path(a.adapter_dir) / "adapter_model.safetensors") if a.adapter_dir else None,
            "benchmark_sha256": cfg["benchmark"]["expected_sha256"], "seconds_total": round(time.time() - t0, 1),
            "torch": torch.__version__, "transformers": __import__("transformers").__version__,
            "peft": __import__("peft").__version__ if a.adapter_dir else None,
            "device": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu", "gpu": gpu,
            "load_seconds": load_seconds, "gpu_memory_after_load_gib": mem_after_load,
            "model_dtype": str(next(model.parameters()).dtype),
            "hf_device_map": {str(k): str(v) for k, v in (getattr(model, "hf_device_map", None) or {}).items()}}
    (out_dir / f"{a.label}_{a.stage}_meta.json").write_text(json.dumps(meta, indent=2, default=str), encoding="utf-8")
    print(f"wrote {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
