"""Dump public method signatures and docstrings of the installed adaption SDK (no network)."""
import inspect
import sys

import adaption
from adaption import resources as R

sys.stdout.reconfigure(encoding="utf-8")

TARGETS = [
    ("datasets", R.datasets.DatasetsResource),
    ("datasets.upload", R.datasets.upload.UploadResource),
    ("datasets.combine", R.datasets.combine.CombineResource),
    ("datasets.custom_evals", R.datasets.custom_evals.CustomEvalsResource),
    ("autoscientist", R.autoscientist.AutoscientistResource),
    ("training_models", R.training_models.TrainingModelsResource),
    ("models", R.models.ModelsResource),
    ("tools", R.tools.ToolsResource),
    ("stacks", R.stacks.StacksResource),
    ("chat.completions", R.chat.completions.CompletionsResource),
    ("responses", R.responses.ResponsesResource),
]

full = set(sys.argv[1:])
print("adaption version:", adaption.__version__)
for name, cls in TARGETS:
    print(f"\n==== client.{name} ====")
    for mname, fn in inspect.getmembers(cls, predicate=inspect.isfunction):
        if mname.startswith("_"):
            continue
        doc = inspect.getdoc(fn) or ""
        first = doc.split("\n\n")[0].replace("\n", " ")
        if name in full or f"{name}.{mname}" in full:
            print(f"\n--- {mname}{inspect.signature(fn)}\n{doc}")
        else:
            print(f"  {mname}: {first[:220]}")
