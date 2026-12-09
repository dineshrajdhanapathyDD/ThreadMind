"""Save the live AutoScientist model list and Invent domain codes (read-only, free).

Usage: python scripts/inspect_models.py
Writes reports/autoscientist_models.json and reports/invent_domains.json.
"""
from __future__ import annotations

from datetime import datetime, timezone

from _common import ROOT, setup_logging, show

from threadmind.adaption_workflow import invent_domains, list_models, write_json


def main() -> int:
    setup_logging()
    models = list_models()
    write_json(ROOT / "reports" / "autoscientist_models.json",
               {"retrieved_at": datetime.now(timezone.utc).isoformat(), "models": models})
    show("AutoScientist models", [{k: m.get(k) for k in ("id", "model_size", "api_model_size", "context_length",
                                                        "methods", "training_types", "train_with_reasoning")}
                                  for m in models])
    domains = invent_domains()
    write_json(ROOT / "reports" / "invent_domains.json", domains)
    print(f"\nInvent domain codes saved to reports/invent_domains.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
