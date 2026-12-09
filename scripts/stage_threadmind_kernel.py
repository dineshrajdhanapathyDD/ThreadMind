"""Stage the PRIVATE ThreadMind smoke-test kernel (local only; push is a separate approved step).

  python scripts/stage_threadmind_kernel.py
Creates kaggle/push/kernel_tm/ with a notebook that runs ONLY:
  run_inference.py --label threadmind --adapter-dir <adapter dataset> --stage smoke --config config/evaluation_kaggle.yaml
Inputs: the private datasets threadmind-eval-inputs (same version the balanced baseline used) and
threadmind-lora-adapter-v1. The adapter files are used as uploaded; nothing is edited.
"""
from __future__ import annotations

import json
import shutil
import sys

from _common import ROOT

USER = "dineshrajdhanapathy"
OUT = ROOT / "kaggle/push/kernel_tm"
NB = "threadmind_eval_tm_smoke.ipynb"

CELLS = [
    ("markdown", "# ThreadMind evaluation: TRAINED-MODEL smoke stage (5 examples)\n"
                 "Base `Qwen/Qwen3.5-4B` + private LoRA adapter. Same script, benchmark and config as the balanced "
                 "baseline smoke run; only `--adapter-dir` is added. Caveat: the adapter metadata names "
                 "`togethercomputer/Qwen3.5-4B`; base-weight identity with `Qwen/Qwen3.5-4B` is not proven."),
    ("code", "import subprocess\nprint(subprocess.run(['nvidia-smi'], capture_output=True, text=True).stdout)"),
    ("code", "!pip install -q -U transformers peft accelerate pyyaml\n"
             "import transformers, peft, torch\nprint('torch', torch.__version__, '| transformers', transformers.__version__, "
             "'| peft', peft.__version__, '| cuda', torch.cuda.is_available())"),
    ("code", "import glob, os, shutil, json, hashlib\nW = '/kaggle/working/tm'\n"
             "def find(name):\n    hits = glob.glob(f'/kaggle/input/**/{name}', recursive=True)\n"
             "    assert len(hits) == 1, f'{name}: expected 1 match, found {hits}'\n    return hits[0]\n"
             "for rel in ['data/benchmarks/threadmind_bench_v1.jsonl', 'config/evaluation_kaggle.yaml', 'scripts/run_inference.py']:\n"
             "    os.makedirs(os.path.join(W, os.path.dirname(rel)), exist_ok=True)\n"
             "    shutil.copy(find(os.path.basename(rel)), os.path.join(W, rel))\n"
             "ADAPTER = os.path.dirname(find('adapter_config.json'))\n"
             "sha = lambda p: hashlib.sha256(open(p,'rb').read()).hexdigest()\n"
             "inputs = {'adapter_dir': ADAPTER, 'adapter_files': {f: sha(os.path.join(ADAPTER, f)) for f in sorted(os.listdir(ADAPTER))},\n"
             "          'eval_manifest': json.load(open(find('MANIFEST.json'))),\n"
             "          'copied': {rel: sha(os.path.join(W, rel)) for rel in ['data/benchmarks/threadmind_bench_v1.jsonl', 'config/evaluation_kaggle.yaml', 'scripts/run_inference.py']}}\n"
             "os.makedirs(os.path.join(W, 'reports/eval'), exist_ok=True)\n"
             "json.dump(inputs, open(os.path.join(W, 'reports/eval/threadmind_smoke_inputs.json'), 'w'), indent=2)\n"
             "print(json.dumps(inputs, indent=2))"),
    ("code", "%cd /kaggle/working/tm\n"
             "!python scripts/run_inference.py --label threadmind --adapter-dir \"$ADAPTER\" --stage smoke --config config/evaluation_kaggle.yaml"),
    ("code", "import json, glob\nm = json.load(open('reports/eval/threadmind_smoke_meta.json'))\n"
             "print({k: m[k] for k in ('model_class','model_dtype','gpu','load_seconds','gpu_memory_after_load_gib','seconds_total',"
             "'example_ids','run_inference_sha256','adapter_sha256','model_load_fallback_errors','peft')})\n"
             "for r in (json.loads(x) for x in open('reports/eval/threadmind_smoke_outputs.jsonl')):\n"
             "    print(r['example_id'], 'in', r['prompt_tokens'], 'out', r['output_tokens'], 's', r['seconds'], 'tok/s', r['tokens_per_second'],\n"
             "          'peak GiB', r['peak_gpu_memory_gib'], 'max_hit', r['hit_max_tokens'])"),
    ("code", "import shutil, subprocess\nopen('reports/eval/threadmind_smoke_pip_freeze.txt','w').write(subprocess.run(['pip','freeze'], capture_output=True, text=True).stdout)\n"
             "open('reports/eval/threadmind_smoke_nvidia_smi.txt','w').write(subprocess.run(['nvidia-smi'], capture_output=True, text=True).stdout)\n"
             "shutil.make_archive('/kaggle/working/threadmind_eval_tm_smoke_outputs', 'zip', 'reports/eval')\nprint('done')"),
]


def main() -> int:
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    cells = []
    for kind, src in CELLS:
        c = {"cell_type": kind, "metadata": {}, "source": src.splitlines(keepends=True)}
        if kind == "code":
            c.update({"execution_count": None, "outputs": []})
        cells.append(c)
    nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                       "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
    (OUT / NB).write_text(json.dumps(nb, indent=1), encoding="utf-8")
    (OUT / "kernel-metadata.json").write_text(json.dumps({
        "id": f"{USER}/threadmind-eval-threadmind-smoke", "title": "threadmind-eval-threadmind-smoke",
        "code_file": NB, "language": "python", "kernel_type": "notebook", "is_private": "true",
        "enable_gpu": "true", "enable_tpu": "false", "enable_internet": "true", "machine_shape": "",
        "dataset_sources": [f"{USER}/threadmind-eval-inputs", f"{USER}/threadmind-lora-adapter-v1"],
        "competition_sources": [], "kernel_sources": [], "model_sources": []}, indent=2), encoding="utf-8")
    code = "\n".join("".join(c["source"]) for c in cells if c["cell_type"] == "code")
    assert "--label threadmind" in code and "--stage smoke" in code and "--label baseline" not in code
    assert "--stage short" not in code and "--stage full" not in code
    print(json.dumps({"kernel_folder": str(OUT.relative_to(ROOT)), "files": sorted(p.name for p in OUT.iterdir())}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
