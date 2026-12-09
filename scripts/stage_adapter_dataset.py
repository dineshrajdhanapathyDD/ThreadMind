"""Stage the PRIVATE Kaggle adapter dataset (local only; upload is a separate approved step).

  python scripts/stage_adapter_dataset.py
Copies, byte for byte and unmodified, only the LoRA weights, adapter config and tokenizer/processor
config files from the extracted AutoScientist archive into kaggle/push/adapter/, plus ADAPTER_MANIFEST.json
and dataset-metadata.json. Excluded: README.md (auto-generated card), trainer_state.json (training log),
the archive itself, and every project file. Fails if any file looks like a secret or training/benchmark data.
"""
from __future__ import annotations

import json
import re
import shutil
import sys

from _common import ROOT, show

from threadmind.adaption_workflow import file_sha256, now

RUN = "dc3d7dda-b817-4464-b462-9a21514cf09d"
SRC = ROOT / "models/checkpoints" / RUN
ARCHIVE = ROOT / "models/checkpoints" / f"{RUN}.tgz"
OUT = ROOT / "kaggle/push/adapter"
INCLUDE = ["adapter_config.json", "adapter_model.safetensors", "tokenizer.json", "tokenizer_config.json",
           "special_tokens_map.json", "chat_template.jinja", "config.json", "preprocessor_config.json",
           "processor_config.json"]
EXCLUDE = {"README.md": "auto-generated model card naming the provider base; not needed for inference",
           "trainer_state.json": "training log; not needed for inference"}
SECRET = re.compile(r"(ADAPTION_API_KEY|KAGGLE_KEY|hf_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|aws_secret_access_key|sk-[A-Za-z0-9]{20,})")
DATA_MARKERS = (b"Research records:", b"TM-BENCH-", b"TM-G2-", b"TM-R100-", b"synthetic record")


def main() -> int:
    present = sorted(p.name for p in SRC.iterdir() if p.is_file())
    unknown = sorted(set(present) - set(INCLUDE) - set(EXCLUDE))
    if unknown:
        print("REFUSING: unexpected files in archive:", unknown)
        return 1
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    files = {}
    for name in INCLUDE:
        src = SRC / name
        b = src.read_bytes()
        if name != "adapter_model.safetensors":
            if SECRET.search(b.decode("utf-8", "replace")):
                print(f"REFUSING: secret-like string in {name}")
                return 1
            if any(m in b for m in DATA_MARKERS):
                print(f"REFUSING: training/benchmark text marker in {name}")
                return 1
        shutil.copy2(src, OUT / name)
        if file_sha256(OUT / name) != file_sha256(src):
            print(f"REFUSING: copy of {name} differs from source")
            return 1
        files[name] = {"bytes": len(b), "sha256": file_sha256(OUT / name)}
    acfg = json.loads((OUT / "adapter_config.json").read_text(encoding="utf-8"))
    manifest = {
        "built_at": now(), "autoscientist_run_id": RUN, "archive_sha256": file_sha256(ARCHIVE),
        "archive_format": "zstd-compressed tar (named .tgz)", "files": files, "excluded_from_archive": EXCLUDE,
        "unmodified": "All files are byte-identical to the extracted archive. adapter_config.json was NOT edited.",
        "format": "PEFT LoRA adapter (not a standalone model)",
        "adapter_declares_base_model": acfg.get("base_model_name_or_path"),
        "evaluation_base_model": "Qwen/Qwen3.5-4B@851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a",
        "UNRESOLVED_COMPATIBILITY_RISK": (
            "The adapter was trained on 'togethercomputer/Qwen3.5-4B' (training provider's copy, not publicly readable). "
            "Architecture and tensor shapes match public Qwen/Qwen3.5-4B, and the tokenizer vocabulary and merges are "
            "identical, but the base WEIGHTS have not been shown to be identical. Results on the public base must be "
            "reported with this caveat until confirmed by the provider."),
        "visibility": "private Kaggle dataset; not a release",
    }
    (OUT / "ADAPTER_MANIFEST.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (OUT / "dataset-metadata.json").write_text(json.dumps({
        "title": "ThreadMind LoRA adapter v1 (private eval)", "id": "dineshrajdhanapathy/threadmind-lora-adapter-v1",
        "licenses": [{"name": "other"}]}, indent=2), encoding="utf-8")
    show("staged adapter dataset", {"folder": str(OUT.relative_to(ROOT)), "files": sorted(p.name for p in OUT.iterdir()),
                                    "total_bytes": sum(p.stat().st_size for p in OUT.iterdir())})
    return 0


if __name__ == "__main__":
    sys.exit(main())
