"""Read-only probe of the Adaption account behind ADAPTION_API_KEY.

Calls only read endpoints plus one Invent request with estimate=True, which the
Adaption docs state "prices the request without creating or charging anything".
The estimate is used solely to read `available_credits` (the team credit balance),
because the SDK has no dedicated balance endpoint.

Never prints the API key. Writes a redacted summary to reports/adaption_probe.json.

Usage:
    python scripts/adaption_probe.py            # all read checks + free estimate
    python scripts/adaption_probe.py --no-estimate
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

log = logging.getLogger("adaption_probe")
REPORT = Path(__file__).resolve().parents[1] / "reports" / "adaption_probe.json"


def _load_dotenv() -> None:
    """Load .env with python-dotenv (never prints values)."""
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False)


def _safe(call_name: str, fn: Any) -> dict[str, Any]:
    try:
        return {"ok": True, "result": fn()}
    except Exception as exc:  # report the failure instead of hiding it
        log.error("%s failed: %s", call_name, type(exc).__name__)
        return {"ok": False, "error_type": type(exc).__name__, "error": str(exc)[:500]}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-estimate", action="store_true", help="skip the free Invent estimate")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    sys.stdout.reconfigure(encoding="utf-8")

    _load_dotenv()
    if not os.environ.get("ADAPTION_API_KEY"):
        log.error("ADAPTION_API_KEY is not set (env or .env). Nothing was called.")
        return 2

    import adaption
    from adaption import Adaption

    client = Adaption()
    out: dict[str, Any] = {
        "probed_at": datetime.now(timezone.utc).isoformat(),
        "sdk_version": adaption.__version__,
        "base_url": str(client.base_url),
        "api_key_present": True,
    }

    out["autoscientist_models"] = _safe(
        "autoscientist.list_models",
        lambda: [m.to_dict() for m in client.autoscientist.list_models().models],
    )
    out["invent_domains"] = _safe(
        "datasets.invent_domains", lambda: client.datasets.invent_domains().to_dict()
    )
    out["datasets"] = _safe(
        "datasets.list",
        lambda: [
            {k: d.to_dict().get(k) for k in ("dataset_id", "name", "status", "row_count", "kind")}
            for d in client.datasets.list()
        ],
    )
    out["autoscientist_runs"] = _safe(
        "autoscientist.list",
        lambda: [
            {k: r.to_dict().get(k) for k in ("id", "dataset_id", "model", "status", "best_win_rate")}
            for r in client.autoscientist.list()
        ],
    )
    out["hosted_models"] = _safe(
        "models.list", lambda: client.models.list(type="hosted").to_dict()
    )

    if not args.no_estimate:
        def _estimate() -> dict[str, Any]:
            r = client.datasets.invent(
                rows=100,
                estimate=True,
                name="threadmind-probe-estimate",
                dataset_prompt=(
                    "Scientific research knowledge reconstruction: given 3-6 research "
                    "records, output structured JSON relationships with evidence attribution."
                ),
            )
            d = r.to_dict()
            return {
                "estimate": d.get("estimate"),
                "id": d.get("id"),  # must be null for an estimate
                "estimated_credits_for_100_rows": d.get("estimated_credits"),
                "available_credits": d.get("available_credits"),
                "inferred_domains": d.get("domains"),
                "inferred_subdomains": d.get("subdomains"),
            }

        out["credit_check"] = _safe("datasets.invent(estimate=True)", _estimate)

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
    for key, val in out.items():
        if isinstance(val, dict) and "ok" in val:
            log.info("%-22s %s", key, "OK" if val["ok"] else f"FAILED ({val['error_type']})")
    log.info("Wrote %s", REPORT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
