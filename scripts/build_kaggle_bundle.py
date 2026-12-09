"""Build the PRIVATE Kaggle input bundle and notebook for the evaluation smoke stage (local).

  python scripts/build_kaggle_bundle.py
Creates kaggle/threadmind-eval-inputs/ (+ .zip) with only what the notebook needs:
  benchmark JSONL, config/evaluation_kaggle.yaml, scripts/run_inference.py, MANIFEST.json,
  and the adapter folder if it has been downloaded (models/checkpoints/<run_id>/).
Also writes kaggle/threadmind_eval_smoke.ipynb. No secrets, no training data are included.
"""
from __future__ import annotations

import json
import shutil
import sys
import zipfile

from _common import ROOT

from threadmind.adaption_workflow import file_sha256, load_state, now

OUT = ROOT / "kaggle" / "threadmind-eval-inputs"
FILES = ["data/benchmarks/threadmind_bench_v1.jsonl", "config/evaluation_kaggle.yaml", "scripts/run_inference.py"]

NOTEBOOK_CELLS = [
    ("markdown", "# ThreadMind evaluation: BASELINE smoke stage (5 examples, base Qwen/Qwen3.5-4B only)\n"
                 "Settings come only from `config/evaluation_kaggle.yaml`. Accelerator: **GPU T4**, Internet: **on**. "
                 "Run all cells in order. No adapter is used in this notebook."),
    ("code", "import subprocess, sys\nprint(subprocess.run(['nvidia-smi'], capture_output=True, text=True).stdout)"),
    ("code", "!pip install -q -U transformers peft accelerate pyyaml\n"
             "import transformers, peft, torch\nprint('torch', torch.__version__, '| transformers', transformers.__version__, "
             "'| peft', peft.__version__, '| cuda', torch.cuda.is_available())"),
    ("code", "# Lay out the files the way run_inference.py expects (it resolves paths from its parent folder)\n"
             "import glob, os, shutil, json\nW = '/kaggle/working/tm'\n"
             "def find(name):\n    hits = glob.glob(f'/kaggle/input/**/{name}', recursive=True)\n"
             "    assert hits, f'{name} not found under /kaggle/input'\n    return hits[0]\n"
             "for rel in ['data/benchmarks/threadmind_bench_v1.jsonl', 'config/evaluation_kaggle.yaml', 'scripts/run_inference.py']:\n"
             "    os.makedirs(os.path.join(W, os.path.dirname(rel)), exist_ok=True)\n"
             "    shutil.copy(find(os.path.basename(rel)), os.path.join(W, rel))\n"
             "adapter = glob.glob('/kaggle/input/**/adapter_config.json', recursive=True)\n"
             "ADAPTER = os.path.dirname(adapter[0]) if adapter else None\n"
             "print('adapter dir:', ADAPTER or 'not included yet (baseline only)')\n"
             "print(json.load(open(find('MANIFEST.json'))))"),
    ("code", "%cd /kaggle/working/tm\n"
             "!python scripts/run_inference.py --label baseline --stage smoke --config config/evaluation_kaggle.yaml"),
    ("code", "import json, glob\nfor f in sorted(glob.glob('reports/eval/*_meta.json')):\n"
             "    m = json.load(open(f))\n"
             "    print(f, '| class', m['model_class'], '| dtype', m['model_dtype'], '| gpu', m['gpu'],\n"
             "          '| load s', m['load_seconds'], '| mem after load GiB', m['gpu_memory_after_load_gib'],\n"
             "          '| total s', m['seconds_total'], '| notes', m['model_load_fallback_errors'])\n"
             "for f in sorted(glob.glob('reports/eval/*_outputs.jsonl')):\n"
             "    rows = [json.loads(x) for x in open(f)]\n"
             "    for r in rows:\n"
             "        print(r['example_id'], 'in', r['prompt_tokens'], 'out', r['output_tokens'], 's', r['seconds'],\n"
             "              'tok/s', r['tokens_per_second'], 'peak GiB', r['peak_gpu_memory_gib'], 'max_hit', r['hit_max_tokens'])\n"
             "    print('--- sample output ---'); print(rows[0]['output'][:1500])"),
    ("code", "import shutil, subprocess\nopen('reports/eval/pip_freeze.txt','w').write(subprocess.run(['pip','freeze'], capture_output=True, text=True).stdout)\n"
             "open('reports/eval/nvidia_smi.txt','w').write(subprocess.run(['nvidia-smi'], capture_output=True, text=True).stdout)\n"
             "shutil.make_archive('/kaggle/working/threadmind_eval_smoke_outputs', 'zip', 'reports/eval')\n"
             "print('Download /kaggle/working/threadmind_eval_smoke_outputs.zip from the Output panel')"),
]
# Baseline-only notebook: the ThreadMind cell is added only after the adapter is downloaded and verified.


def notebook() -> dict:
    cells = []
    for kind, src in NOTEBOOK_CELLS:
        c = {"cell_type": kind, "metadata": {}, "source": src.splitlines(keepends=True)}
        if kind == "code":
            c.update({"execution_count": None, "outputs": []})
        cells.append(c)
    return {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                         "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}


def main() -> int:
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    manifest = {"built_at": now(), "files": {}, "adapter": None,
                "note": "Private evaluation inputs. Not a release. Contains no training data and no credentials."}
    for rel in FILES:
        dst = OUT / rel.split("/")[-1]
        shutil.copy(ROOT / rel, dst)
        manifest["files"][dst.name] = file_sha256(dst)
    run = load_state().get("runs", {}).get("threadmind-sft", {})
    adir = ROOT / "models" / "checkpoints" / str(run.get("run_id", ""))
    with_adapter = "--with-adapter" in sys.argv  # baseline bundle stays adapter-free
    found = next(adir.rglob("adapter_config.json"), None) if with_adapter and run and adir.exists() else None
    if with_adapter and not found:
        print("REFUSING: --with-adapter given but no downloaded adapter found")
        return 1
    if found:
        cfg = found.parent
        shutil.copytree(cfg, OUT / "adapter")
        manifest["adapter"] = {"run_id": run["run_id"],
                               "adapter_model_sha256": file_sha256(OUT / "adapter" / "adapter_model.safetensors")}
    (OUT / "MANIFEST.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    z = OUT.with_suffix(".zip")
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in OUT.rglob("*"):
            if p.is_file():
                zf.write(p, p.relative_to(OUT))
    (ROOT / "kaggle" / "threadmind_eval_smoke.ipynb").write_text(json.dumps(notebook(), indent=1), encoding="utf-8")
    print(json.dumps({"bundle": str(z.relative_to(ROOT)), "bundle_bytes": z.stat().st_size,
                      "notebook": "kaggle/threadmind_eval_smoke.ipynb", **manifest}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
