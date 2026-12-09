"""Print the exact signatures of the SDK methods ThreadMind wraps (offline, no network)."""
from __future__ import annotations

import inspect
import re
import sys

import adaption
from adaption import resources as R

sys.stdout.reconfigure(encoding="utf-8")

METHODS = {
    R.datasets.DatasetsResource: ["list", "get", "get_status", "wait_for_completion", "invent", "invent_domains",
                                  "upload_file", "adapt", "download", "expand", "augment", "get_evaluation",
                                  "wait_for_evaluation", "get_export_links", "delete"],
    R.autoscientist.AutoscientistResource: ["list_models", "recommend_hyperparams", "create", "get", "list",
                                            "wait_for_completion", "download", "cancel"],
}


def clean(sig: str) -> str:
    sig = re.sub(r"<adaption\.Omit object at 0x[0-9A-Fa-f]+>", "OMIT", sig)
    return re.sub(r", extra_headers: .*?(?=\) ->)", "", sig)


print("adaption", adaption.__version__)
for cls, names in METHODS.items():
    for name in names:
        print(f"{cls.__name__}.{name}{clean(str(inspect.signature(getattr(cls, name))))}\n")
