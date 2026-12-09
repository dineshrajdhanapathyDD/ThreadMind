"""Stage the PRIVATE trained-adapter 20-example kernel `threadmind-eval-trained-short` (local only).

Derived from kaggle/push/kernel_tm_short (already verified) with three changes, none affecting inference:
  1. pip versions pinned to those the baseline short run recorded (transformers 5.27.0, peft 0.22.0,
     accelerate 1.16.0, tokenizers 0.23.3) instead of `-U`;
  2. kernel slug / notebook name `threadmind-eval-trained-short`;
  3. extra final step: write one JSON file per prediction and zip everything as
     threadmind_eval_trained_short_outputs.zip.
The run_inference.py command line is copied unchanged and asserted.
"""
from __future__ import annotations

import json
import shutil
import sys

from _common import ROOT

SRC = ROOT / "kaggle/push/kernel_tm_short"
OUT = ROOT / "kaggle/push/kernel_trained_short"
SLUG = "threadmind-eval-trained-short"
NB = "threadmind-eval-trained-short.ipynb"
PIN = "!pip install -q transformers==5.27.0 peft==0.22.0 accelerate==1.16.0 tokenizers==0.23.3 pyyaml\n"
RUN_CMD = ('!python scripts/run_inference.py --label threadmind --adapter-dir "$ADAPTER" --stage short '
           '--config config/evaluation_kaggle.yaml')

FINAL = ("import json, os, shutil, subprocess\n"
         "os.makedirs('reports/eval/predictions', exist_ok=True)\n"
         "for line in open('reports/eval/threadmind_short_outputs.jsonl'):\n"
         "    r = json.loads(line)\n"
         "    json.dump(r, open(f\"reports/eval/predictions/{r['example_id']}.json\", 'w'), indent=2)\n"
         "print(len(os.listdir('reports/eval/predictions')), 'prediction files')\n"
         "open('reports/eval/threadmind_short_pip_freeze.txt','w').write(subprocess.run(['pip','freeze'], capture_output=True, text=True).stdout)\n"
         "open('reports/eval/threadmind_short_nvidia_smi.txt','w').write(subprocess.run(['nvidia-smi'], capture_output=True, text=True).stdout)\n"
         "shutil.make_archive('/kaggle/working/threadmind_eval_trained_short_outputs', 'zip', 'reports/eval')\nprint('done')")


def main() -> int:
    meta = json.loads((SRC / "kernel-metadata.json").read_text(encoding="utf-8"))
    nb = json.loads((SRC / meta["code_file"]).read_text(encoding="utf-8"))
    cells = nb["cells"]
    src = ["".join(c["source"]) for c in cells]
    pip_i = next(i for i, s in enumerate(src) if s.startswith("!pip install"))
    run_i = next(i for i, s in enumerate(src) if "python scripts/run_inference.py" in s)
    assert RUN_CMD in src[run_i], src[run_i]
    lines = src[pip_i].splitlines(keepends=True)
    lines[0] = PIN
    cells[pip_i]["source"] = lines
    cells[-1]["source"] = FINAL.splitlines(keepends=True)
    cells[0]["source"] = [s.replace("SHORT stage", "SHORT stage (trained adapter, 20 examples)") for s in cells[0]["source"]]
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    (OUT / NB).write_text(json.dumps(nb, indent=1), encoding="utf-8")
    meta.update({"id": f"dineshrajdhanapathy/{SLUG}", "title": SLUG, "code_file": NB})
    assert meta["is_private"] == "true" and meta["enable_gpu"] == "true"
    assert meta["dataset_sources"] == ["dineshrajdhanapathy/threadmind-eval-inputs", "dineshrajdhanapathy/threadmind-lora-adapter-v1"]
    (OUT / "kernel-metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    code = "\n".join("".join(c["source"]) for c in cells if c["cell_type"] == "code")
    assert code.count("run_inference.py --label") == 1 and "--stage short" in code and "--label baseline" not in code
    print(json.dumps({"folder": str(OUT.relative_to(ROOT)), "metadata": meta, "run_command": RUN_CMD}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
